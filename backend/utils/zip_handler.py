import os
import shutil
import zipfile
from typing import Dict, List, Tuple
from backend.models.schemas import FolderNode
from backend.utils.logger import logger

IGNORE_DIRS = {
    "node_modules", 
    ".git", 
    "dist", 
    "build", 
    "venv", 
    "__pycache__",
    ".vscode",
    ".idea"
}

SUPPORTED_EXTENSIONS = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".java": "java",
    ".cpp": "cpp",
    ".c": "c",
    ".cs": "csharp",
    ".php": "php",
    ".go": "go",
    ".rs": "rust",
    ".kt": "kotlin",
    ".swift": "swift",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".sql": "sql",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json"
}

MAX_UNCOMPRESSED_SIZE = 500 * 1024 * 1024  # 500MB safety ceiling for decompressed content
MAX_ZIP_FILES = 10000  # limit maximum number of files in a ZIP archive

def safe_zip_extract(zip_filepath: str, extract_to_dir: str) -> None:
    """
    Safely extracts a ZIP file to extract_to_dir.
    Guards against Zip Slip (directory traversal) and decompression bombs.
    """
    logger.info(f"Extracting archive {zip_filepath} safely to {extract_to_dir}")
    os.makedirs(extract_to_dir, exist_ok=True)
    
    total_uncompressed_size = 0
    
    with zipfile.ZipFile(zip_filepath, 'r') as zip_ref:
        # Enforce maximum file count limit
        if len(zip_ref.infolist()) > MAX_ZIP_FILES:
            raise ValueError(f"Too many files in the ZIP archive. Limit is {MAX_ZIP_FILES}.")

        # 1. First pass: Pre-check Zip Slip and total size before writing any file
        for member in zip_ref.infolist():
            # Resolve target path and verify it lies inside target directory (Zip Slip check)
            target_path = os.path.abspath(os.path.join(extract_to_dir, member.filename))
            base_dir_abs = os.path.abspath(extract_to_dir)
            
            # Zip Slip detection: target path must start with extraction directory path
            if not target_path.startswith(base_dir_abs + os.sep) and target_path != base_dir_abs:
                raise ValueError(f"Zip Slip security exception: Member {member.filename} attempts traversal.")
                
            total_uncompressed_size += member.file_size
            if total_uncompressed_size > MAX_UNCOMPRESSED_SIZE:
                raise ValueError("Decompression bomb protection triggered. Uncompressed size exceeds limit.")
        
        # 2. Second pass: Extract contents
        for member in zip_ref.infolist():
            target_path = os.path.abspath(os.path.join(extract_to_dir, member.filename))
            
            if member.is_dir():
                os.makedirs(target_path, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(target_path), exist_ok=True)
                with zip_ref.open(member) as source, open(target_path, "wb") as target:
                    shutil.copyfileobj(source, target)
                    
    logger.info(f"Successfully and safely extracted {zip_filepath}")

def is_binary_file(filepath: str) -> bool:
    """
    Checks if a file is binary by searching for null bytes or checking extensions.
    """
    _, ext = os.path.splitext(filepath)
    binary_extensions = {
        ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".tar", ".gz", 
        ".rar", ".exe", ".dll", ".so", ".dylib", ".bin", ".woff", ".woff2", 
        ".ttf", ".eot", ".mp4", ".mov", ".webm", ".mp3", ".wav", ".class", ".pyc"
    }
    if ext.lower() in binary_extensions:
        return True
        
    try:
        with open(filepath, 'rb') as f:
            chunk = f.read(1024)
            if b'\x00' in chunk:
                return True
    except Exception:
        return True
    return False

def detect_language(filepath: str) -> str:
    """
    Auto-detects code language using filename extension or matching syntactic patterns.
    Returns language name, or 'text' as standard fallback. Returns 'binary' if file is non-text.
    """
    _, ext = os.path.splitext(filepath)
    ext = ext.lower()
    
    # 1. Direct extension match
    if ext in SUPPORTED_EXTENSIONS:
        return SUPPORTED_EXTENSIONS[ext]
        
    # 2. Skip if binary
    if is_binary_file(filepath):
        return "binary"

    # 3. Read header to detect based on file content patterns
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            head = f.read(1024)
            
        # Check shebang
        if head.startswith("#!"):
            line = head.split("\n")[0]
            if "python" in line: return "python"
            if "node" in line: return "javascript"
            if "sh" in line or "bash" in line: return "shell"
            
        # Check common syntax markers
        if "<?php" in head: return "php"
        if "import React" in head or "import {" in head: return "typescript" if ext == ".tsx" else "javascript"
        if "public class " in head and "public static void main" in head: return "java"
        if "#include <iostream>" in head or "#include <vector>" in head: return "cpp"
        if "package main" in head and "import (" in head: return "go"
        if "fn main()" in head or "use std::" in head: return "rust"
        if "SELECT " in head and "FROM " in head: return "sql"
        if "apiVersion:" in head or "metadata:" in head: return "yaml"
        if head.strip().startswith("{") and head.strip().endswith("}"): return "json"
        
    except Exception:
        pass
        
    return "text"

def build_structure(path: str, root_path: str) -> Tuple[FolderNode, int, int, Dict[str, int]]:
    """
    Recursively scans the directory and builds a FolderNode tree while ignoring
    specified directories and filtering out binary assets.
    """
    name = os.path.basename(path) or "root"
    rel_path = os.path.relpath(path, root_path).replace("\\", "/")
    if rel_path == ".":
        rel_path = ""
        
    if os.path.isdir(path):
        children_nodes = []
        tot_files = 0
        tot_lines = 0
        langs = {}
        
        try:
            entries = os.listdir(path)
        except Exception as e:
            logger.error(f"Failed to list directory {path}: {e}")
            entries = []
            
        for entry in sorted(entries):
            entry_path = os.path.join(path, entry)
            
            # Check ignored directories
            if os.path.isdir(entry_path) and entry in IGNORE_DIRS:
                continue
                
            child_node, child_files, child_lines, child_langs = build_structure(entry_path, root_path)
            
            # Prune empty folders (folders that don't contain any valid files)
            if os.path.isdir(entry_path):
                if child_files > 0:
                    children_nodes.append(child_node)
                    tot_files += child_files
                    tot_lines += child_lines
                    for l, count in child_langs.items():
                        langs[l] = langs.get(l, 0) + count
            else:
                # File checks
                lang = detect_language(entry_path)
                if lang != "binary":
                    children_nodes.append(child_node)
                    tot_files += child_files
                    tot_lines += child_lines
                    for l, count in child_langs.items():
                        langs[l] = langs.get(l, 0) + count
                        
        return FolderNode(
            name=name,
            type="directory",
            path=rel_path,
            children=children_nodes
        ), tot_files, tot_lines, langs
    else:
        # File parsing
        lang = detect_language(path)
        
        if lang == "binary":
            return FolderNode(
                name=name,
                type="file",
                path=rel_path,
                language="binary",
                lines=0
            ), 0, 0, {}
            
        line_count = 0
        try:
            # Optimize line count reading for speed
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                line_count = sum(1 for _ in f)
        except Exception as e:
            logger.warning(f"Failed to read file lines for {path}: {e}")
            
        return FolderNode(
            name=name,
            type="file",
            path=rel_path,
            language=lang,
            lines=line_count
        ), 1, line_count, {lang: 1}

def scan_project_directory(directory_path: str) -> Tuple[FolderNode, int, int, Dict[str, int]]:
    """
    Wrapper to scan the project directory and return stats.
    """
    return build_structure(directory_path, directory_path)

def get_project_files(dir_path: str) -> List[str]:
    """
    Recursively retrieves all valid code files under dir_path, excluding IGNORE_DIRS.
    Shared utility used by RAGService, RepoUnderstandingService, and StaticAnalysisService.
    Includes unknown extensions if they are determined to be text files (not binary).
    """
    project_files = []
    for root, dirs, files in os.walk(dir_path):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        for file in files:
            filepath = os.path.join(root, file)
            _, ext = os.path.splitext(file)
            if ext.lower() in SUPPORTED_EXTENSIONS:
                project_files.append(filepath)
            elif not is_binary_file(filepath):
                project_files.append(filepath)
    return project_files

