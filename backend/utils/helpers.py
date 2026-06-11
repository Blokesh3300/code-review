import os
import shutil
import uuid
from typing import Set
from fastapi import UploadFile
from backend.utils.logger import logger

ALLOWED_EXTENSIONS: Set[str] = {
    "py", "js", "ts", "html", "css", "go", "java", "cpp", "c", "h", "cs", "rs", "php", "rb", "sh", "yml", "yaml", "json", "md"
}

def is_allowed_file(filename: str) -> bool:
    """
    Check if the file has a permitted extension.
    """
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS

def generate_unique_filename(filename: str) -> str:
    """
    Generate a unique filename using UUID to prevent collisions.
    """
    ext = filename.rsplit(".", 1)[1].lower() if "." in filename else "txt"
    return f"{uuid.uuid4().hex}.{ext}"

def save_uploaded_file(upload_file: UploadFile, destination_dir: str) -> str:
    """
    Save an uploaded file safely to the specified directory.
    Returns the absolute path to the saved file.
    """
    os.makedirs(destination_dir, exist_ok=True)
    filename = generate_unique_filename(upload_file.filename or "file")
    filepath = os.path.join(destination_dir, filename)
    
    logger.info(f"Saving uploaded file {upload_file.filename} to {filepath}")
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)
        
    return filepath

def read_file_content(filepath: str) -> str:
    """
    Read contents of a local file safely.
    """
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception as e:
        logger.error(f"Error reading file {filepath}: {e}")
        raise e
