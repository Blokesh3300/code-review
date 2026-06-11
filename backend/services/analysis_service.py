import os
import re
import hashlib
from typing import Dict, List, Tuple, Set
from backend.utils.logger import logger
from backend.utils.zip_handler import get_project_files, IGNORE_DIRS, SUPPORTED_EXTENSIONS
from backend.models.schemas import ProjectAnalysisResponse

class ProjectAnalysisService:
    def __init__(self):
        pass


    def check_folder_structure(self, dir_path: str, files: List[str]) -> List[str]:
        """
        Checks directory depth, counts files per folder, and evaluates standard organization.
        """
        issues = []
        max_depth = 0
        dir_counts = {}

        for file in files:
            rel_path = os.path.relpath(file, dir_path)
            parts = rel_path.split(os.sep)
            depth = len(parts) - 1
            if depth > max_depth:
                max_depth = depth

            parent_dir = os.path.dirname(file)
            dir_counts[parent_dir] = dir_counts.get(parent_dir, 0) + 1

        if max_depth > 4:
            issues.append(f"Directory nesting depth is too high (max depth: {max_depth}). Consider flattening the layout.")

        for folder, count in dir_counts.items():
            rel_folder = os.path.relpath(folder, dir_path)
            if count > 15:
                issues.append(f"Folder '{rel_folder}' contains {count} files. Consider splitting into subdirectories.")

        # Check for modular separation (e.g. at least 2 distinct modules/packages or directories)
        subdirs = [d for d in os.listdir(dir_path) if os.path.isdir(os.path.join(dir_path, d)) and d not in IGNORE_DIRS]
        if not subdirs:
            issues.append("Project lacks directory layout modularity. All files are placed in the root directory.")

        return issues

    def check_naming_conventions(self, files: List[str], dir_path: str) -> List[str]:
        """
        Scans filenames for standard naming conventions based on language.
        """
        issues = []
        snake_case_pattern = re.compile(r"^[a-z0-9_]+$")
        pascal_case_pattern = re.compile(r"^[A-Z][a-zA-Z0-9]*$")
        camel_case_pattern = re.compile(r"^[a-z][a-zA-Z0-9]*$")

        for file in files:
            filename, ext = os.path.splitext(os.path.basename(file))
            rel_path = os.path.relpath(file, dir_path)
            
            # Skip init files
            if filename == "__init__":
                continue

            if ext == ".py":
                if not snake_case_pattern.match(filename):
                    issues.append(f"Python file '{rel_path}' should use snake_case naming conventions.")
            elif ext in [".js", ".ts"]:
                if not (camel_case_pattern.match(filename) or pascal_case_pattern.match(filename) or "-" in filename):
                    issues.append(f"JavaScript/TypeScript file '{rel_path}' should use camelCase, PascalCase, or kebab-case.")
            elif ext == ".java":
                if not pascal_case_pattern.match(filename):
                    issues.append(f"Java file '{rel_path}' class file should use PascalCase.")
            elif ext == ".go":
                if not snake_case_pattern.match(filename) and not camel_case_pattern.match(filename):
                    issues.append(f"Go source file '{rel_path}' naming violation.")

        return issues

    def check_duplicates(self, files: List[str], dir_path: str) -> List[str]:
        """
        Detects duplicate files in the repository using MD5 checksum hashing.
        """
        issues = []
        hashes: Dict[str, List[str]] = {}

        # Scale optimization: limit deep file reads for duplicates check in large repos
        files_to_hash = files
        if len(files) > 100:
            files_to_hash = files[:50]

        for file in files_to_hash:
            try:
                with open(file, "rb") as f:
                    content = f.read()
                    
                # Skip tiny files
                if len(content) < 50:
                    continue
                    
                file_hash = hashlib.md5(content).hexdigest()
                hashes.setdefault(file_hash, []).append(file)
            except Exception as e:
                logger.warning(f"Failed to hash file {file}: {e}")

        for h, file_list in hashes.items():
            if len(file_list) > 1:
                rel_paths = [os.path.relpath(f, dir_path) for f in file_list]
                issues.append(f"Duplicate files detected: {', '.join(rel_paths)}")

        return issues

    def check_large_files(self, files: List[str], dir_path: str) -> List[str]:
        """
        Flags files with size > 100KB or lines of code > 500.
        """
        issues = []
        for file in files:
            rel_path = os.path.relpath(file, dir_path)
            try:
                size_kb = os.path.getsize(file) / 1024
                
                with open(file, "r", encoding="utf-8", errors="ignore") as f:
                    lines = sum(1 for _ in f)

                if lines > 500:
                    issues.append(f"Large file detected: '{rel_path}' contains {lines} lines. Consider refactoring.")
                elif size_kb > 100:
                    issues.append(f"Heavy file detected: '{rel_path}' is {size_kb:.1f}KB. Consider modularizing code.")
            except Exception as e:
                logger.warning(f"Error checking file sizing for {file}: {e}")
                
        return issues

    def check_dead_code(self, files: List[str], dir_path: str) -> List[str]:
        """
        Finds unused Python imports or simple dead code templates via regex parsing.
        """
        issues = []
        
        # Scale optimization: cap python files check in large repos
        py_files = [f for f in files if f.endswith(".py")]
        if len(files) > 100:
            py_files = py_files[:30]

        for file in py_files:
            _, ext = os.path.splitext(file)
            rel_path = os.path.relpath(file, dir_path)

            try:
                with open(file, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()

                # Basic regex for python imports
                # e.g., "import sys" -> check if "sys" occurs elsewhere in the code
                import_pattern = re.compile(r"^\s*(?:import|from)\s+([a-zA-Z0-9_]+)", re.MULTILINE)
                imports = import_pattern.findall(content)
                
                for imp in set(imports):
                    # Skip common local package imports or package-level checks
                    if imp in ["__future__"]:
                        continue
                        
                    # Find count of imported word. If it occurs only once (its own import line), it is unused.
                    occurrences = len(re.findall(r"\b" + re.escape(imp) + r"\b", content))
                    if occurrences == 1:
                        issues.append(f"Unused import '{imp}' detected in Python script '{rel_path}'.")
            except Exception as e:
                logger.warning(f"Failed checking dead code for {file}: {e}")

        return issues

    def check_dependencies(self, files: List[str], dir_path: str) -> List[str]:
        """
        Scans for basic dependency discrepancies (e.g. missing packages or circular imports).
        """
        issues = []
        python_imports: Dict[str, Set[str]] = {}

        # Scale optimization: cap local import checks in large repos
        py_files = [f for f in files if f.endswith(".py")]
        if len(files) > 100:
            py_files = py_files[:30]

        # 1. Parse Python imports to check for circular paths
        for file in py_files:
            filename, ext = os.path.splitext(os.path.basename(file))
            module_name = filename
            rel_path = os.path.relpath(file, dir_path)
            
            try:
                with open(file, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                    
                # Find local imports from within the directory
                local_imports = re.findall(r"^\s*(?:import|from)\s+([a-zA-Z0-9_]+)", content, re.MULTILINE)
                python_imports[module_name] = set(local_imports)
            except Exception as e:
                logger.warning(f"Dependency parser error for {file}: {e}")

        # Simple circular import check: A imports B and B imports A
        checked_pairs = set()
        for mod, imps in python_imports.items():
            for imp in imps:
                if imp in python_imports and mod in python_imports[imp]:
                    pair = tuple(sorted([mod, imp]))
                    if pair not in checked_pairs:
                        checked_pairs.add(pair)
                        issues.append(f"Circular dependency warning: '{mod}' and '{imp}' import each other.")

        # 2. Check requirements.txt presence
        req_path = os.path.join(dir_path, "requirements.txt")
        has_python_files = any(f.endswith(".py") for f in files)
        if has_python_files and not os.path.exists(req_path):
            issues.append("Python project detected, but 'requirements.txt' is missing from the root folder.")

        return issues

    def analyze_repository(self, dir_path: str) -> ProjectAnalysisResponse:
        """
        Aggregates all analysis modules and computes scores.
        """
        logger.info(f"Starting repository analysis for path: {dir_path}")
        
        if not os.path.exists(dir_path):
            return ProjectAnalysisResponse(
                success=False,
                architecture_score=0,
                maintainability_score=0,
                scalability_score=0,
                error="Target analysis directory path does not exist."
            )

        try:
            files = get_project_files(dir_path)
            
            if not files:
                return ProjectAnalysisResponse(
                    success=True,
                    architecture_score=100,
                    maintainability_score=100,
                    scalability_score=100,
                    architecture_issues=["No supportable source files found in the directory."]
                )

            # Invoke individual modules
            folder_issues = self.check_folder_structure(dir_path, files)
            naming_issues = self.check_naming_conventions(files, dir_path)
            duplicate_issues = self.check_duplicates(files, dir_path)
            large_files_issues = self.check_large_files(files, dir_path)
            dead_code_issues = self.check_dead_code(files, dir_path)
            dep_issues = self.check_dependencies(files, dir_path)

            # Architecture check layering coupling
            arch_issues = []
            service_files = [f for f in files if "services/" in os.path.relpath(f, dir_path).replace("\\", "/")]
            if len(files) > 100:
                service_files = service_files[:30]
                
            for file in service_files:
                rel_path = os.path.relpath(file, dir_path).replace("\\", "/")
                try:
                    with open(file, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    if "backend.routes" in content or "from routes" in content:
                        arch_issues.append(f"Layering coupling violation: Service '{rel_path}' imports from the route layer.")
                except:
                    pass

            # Combine folder structure issues as part of architecture issues or keep split
            all_arch_issues = folder_issues + arch_issues

            # Score calculations (base 100)
            arch_score = max(0, 100 - (len(folder_issues) * 10) - (len(arch_issues) * 15) - (len([d for d in dep_issues if "Circular" in d]) * 20))
            
            maint_score = max(0, 100 - (len(naming_issues) * 4) - (len(large_files_issues) * 8) - (len(duplicate_issues) * 12) - (len(dead_code_issues) * 4))
            
            # Scalability score is impacted by code bloat (large files), coupling, and circular dependencies
            scal_score = max(0, 100 - (len(large_files_issues) * 10) - (len(dep_issues) * 10) - (len(arch_issues) * 15) - (len(folder_issues) * 8))

            return ProjectAnalysisResponse(
                success=True,
                architecture_score=int(arch_score),
                maintainability_score=int(maint_score),
                scalability_score=int(scal_score),
                folder_structure_issues=folder_issues,
                architecture_issues=all_arch_issues,
                naming_convention_issues=naming_issues,
                duplicate_code_issues=duplicate_issues,
                large_files_issues=large_files_issues,
                dead_code_issues=dead_code_issues,
                dependency_issues=dep_issues
            )
        except Exception as e:
            logger.error(f"Failed to analyze repository: {e}", exc_info=True)
            return ProjectAnalysisResponse(
                success=False,
                architecture_score=0,
                maintainability_score=0,
                scalability_score=0,
                error=f"Internal analysis failure: {str(e)}"
            )

# Global service instance
analysis_service = ProjectAnalysisService()
