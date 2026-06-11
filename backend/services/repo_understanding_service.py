import os
import re
import ast
import json
import numpy as np
from typing import List, Dict, Set, Tuple, Optional
import google.generativeai as genai
from backend.utils.logger import logger
from backend.utils.zip_handler import get_project_files
from backend.models.schemas import RepoIndexResponse, RepoQueryResponse

try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    logger.warning("FAISS library not found in RepoUnderstandingService. Falling back to NumPy-based similarity.")

class RepoUnderstandingService:
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        self.configured = False
        if self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.configured = True
            except Exception as e:
                logger.error(f"Failed to configure Gemini SDK in RepoUnderstandingService: {e}")

        # In-memory index data
        self.workspace_path: Optional[str] = None
        self.file_nodes: Dict[str, dict] = {}  # { rel_path: { classes, functions, imports, summary } }
        self.dependency_graph: Dict[str, List[str]] = {}  # { rel_path: [imported_rel_paths] }
        self.index_vectors: Optional[np.ndarray] = None
        self.vector_to_file: List[str] = []  # Maps vector index to relative file path
        self.faiss_index = None


    def parse_python_file(self, filepath: str) -> Tuple[List[str], List[str], List[str]]:
        """
        Parses python code using AST to extract defined classes, functions, and imports.
        """
        classes = []
        functions = []
        imports = []
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    classes.append(node.name)
                elif isinstance(node, ast.FunctionDef):
                    functions.append(node.name)
                elif isinstance(node, ast.Import):
                    for name in node.names:
                        imports.append(name.name)
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        imports.append(node.module)
        except Exception as e:
            logger.warning(f"AST parsing failed for {filepath}: {e}")
        return classes, functions, imports

    def parse_generic_file(self, filepath: str) -> Tuple[List[str], List[str], List[str]]:
        """
        Regex-based generic file parser for non-python files (JS/TS, C++, Java, Go).
        """
        classes = []
        functions = []
        imports = []
        
        # Regex patterns
        class_pattern = re.compile(r"\bclass\s+([A-Za-z0-9_]+)")
        func_pattern = re.compile(r"\b(?:function|fn|func)\s+([A-Za-z0-9_]+)|([A-Za-z0-9_]+)\s*\([^)]*\)\s*\{")
        import_pattern = re.compile(r"\b(?:import|use|require|include)\b.*['\"<]([a-zA-Z0-9_\-\.\/]+)['\">]")

        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    # Search classes
                    class_match = class_pattern.search(line)
                    if class_match:
                        classes.append(class_match.group(1))

                    # Search imports
                    import_match = import_pattern.search(line)
                    if import_match:
                        imports.append(import_match.group(1))

                    # Search functions
                    func_match = func_pattern.search(line)
                    if func_match:
                        name = func_match.group(1) or func_match.group(2)
                        # Filter out common control keywords matched by regex
                        if name and name not in ["if", "for", "while", "switch", "catch", "return"]:
                            functions.append(name)
        except Exception as e:
            logger.warning(f"Generic regex parsing failed for {filepath}: {e}")
            
        return list(set(classes)), list(set(functions)), list(set(imports))

    def resolve_dependencies(self, imports: List[str], current_file_rel: str, all_files_rel: List[str]) -> List[str]:
        """
        Matches extracted import names to actual file paths inside the project.
        """
        resolved = []
        for imp in imports:
            # Normalize dots/slashes
            norm_imp = imp.replace(".", "/").lower()
            
            # Check relative file matches
            match_found = False
            for other_file in all_files_rel:
                if other_file == current_file_rel:
                    continue
                    
                other_file_lower = other_file.lower()
                other_base, _ = os.path.splitext(other_file_lower)
                
                # Check match cases
                if norm_imp in other_base or other_base in norm_imp:
                    resolved.append(other_file)
                    match_found = True
                    break
                    
                # Match filename base
                other_name = os.path.basename(other_file_lower)
                other_name_base, _ = os.path.splitext(other_name)
                if other_name_base == norm_imp:
                    resolved.append(other_file)
                    match_found = True
                    break
            
            if not match_found and "/" in norm_imp:
                # Fallback: check if the import string ends with any file name
                imp_parts = norm_imp.split("/")
                last_part = imp_parts[-1]
                for other_file in all_files_rel:
                    other_name_base = os.path.splitext(os.path.basename(other_file).lower())[0]
                    if other_name_base == last_part:
                        resolved.append(other_file)
                        break

        return list(set(resolved))

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generates embeddings using Gemini models. Defaults to SHA256 mock embeddings if unconfigured.
        """
        if not self.configured:
            # Generate deterministic mock embedding
            import hashlib, struct, random
            embeddings = []
            for t in texts:
                h = hashlib.sha256(t.encode("utf-8")).digest()
                seed = struct.unpack(">I", h[:4])[0]
                rng = random.Random(seed)
                embeddings.append([rng.uniform(-0.1, 0.1) for _ in range(768)])
            return embeddings

        embeddings = []
        batch_size = 100
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            try:
                response = genai.embed_content(
                    model="models/text-embedding-004",
                    contents=batch,
                    task_type="retrieval_document"
                )
                if isinstance(response, dict):
                    batch_embs = response.get("embedding", [])
                else:
                    batch_embs = getattr(response, "embedding", [])
                embeddings.extend(batch_embs)
            except Exception as e:
                logger.error(f"Failed to generate embeddings in RepoUnderstanding: {e}")
                # Mock fallback for this batch
                import hashlib, struct, random
                for t in batch:
                    h = hashlib.sha256(t.encode("utf-8")).digest()
                    seed = struct.unpack(">I", h[:4])[0]
                    rng = random.Random(seed)
                    embeddings.append([rng.uniform(-0.1, 0.1) for _ in range(768)])
        return embeddings

    async def build_repo_index(self, dir_path: str) -> RepoIndexResponse:
        """
        Scans workspace, builds AST/regex dependency graph, maps files, and builds FAISS index.
        """
        logger.info(f"RepoUnderstanding: Building repository map for {dir_path}")
        if not os.path.exists(dir_path) or not os.path.isdir(dir_path):
            return RepoIndexResponse(success=False, total_files=0, dependency_graph={}, error="Directory does not exist")

        self.workspace_path = dir_path
        self.file_nodes = {}
        self.dependency_graph = {}
        self.vector_to_file = []
        
        try:
            files = get_project_files(dir_path)
            if not files:
                return RepoIndexResponse(success=True, total_files=0, dependency_graph={})

            all_files_rel = [os.path.relpath(f, dir_path).replace("\\", "/") for f in files]

            # 1. Parse definitions and imports
            for file, rel_path in zip(files, all_files_rel):
                # Skip files larger than 1MB to prevent resource exhaustion and slow analysis
                if os.path.getsize(file) > 1024 * 1024:
                    logger.warning(f"RepoUnderstandingService: Skipping parsing for large file {rel_path} (>1MB)")
                    continue
                _, ext = os.path.splitext(file)
                if ext == ".py":
                    classes, functions, imports = self.parse_python_file(file)
                else:
                    classes, functions, imports = self.parse_generic_file(file)

                self.file_nodes[rel_path] = {
                    "classes": classes,
                    "functions": functions,
                    "imports": imports,
                    "lang": ext[1:] if ext else "text"
                }

            # 2. Resolve local import references to build dependency graph
            for rel_path, node in self.file_nodes.items():
                resolved_deps = self.resolve_dependencies(node["imports"], rel_path, all_files_rel)
                self.dependency_graph[rel_path] = resolved_deps
                node["resolved_dependencies"] = resolved_deps

                # Compile text summary for this node
                summary_text = (
                    f"File Module Path: {rel_path}\n"
                    f"Code Language: {node['lang']}\n"
                    f"Defined Classes: {', '.join(node['classes']) if node['classes'] else 'None'}\n"
                    f"Defined Methods: {', '.join(node['functions']) if node['functions'] else 'None'}\n"
                    f"Imports Dependencies: {', '.join(resolved_deps) if resolved_deps else 'None'}\n"
                )
                node["summary"] = summary_text

            # 3. Create vector embeddings for structural summaries
            summaries_to_embed = [node["summary"] for node in self.file_nodes.values()]
            self.vector_to_file = list(self.file_nodes.keys())
            embeddings = await self.get_embeddings(summaries_to_embed)

            # 4. Construct FAISS index
            self.index_vectors = np.array(embeddings, dtype="float32")
            dimension = self.index_vectors.shape[1]
            if FAISS_AVAILABLE:
                self.faiss_index = faiss.IndexFlatL2(dimension)
                self.faiss_index.add(self.index_vectors)
                logger.info(f"RepoUnderstanding: Loaded FAISS L2 structural index with {len(self.vector_to_file)} vectors.")
            else:
                self.faiss_index = None
                logger.info(f"RepoUnderstanding: Loaded NumPy structural index with {len(self.vector_to_file)} vectors.")

            return RepoIndexResponse(
                success=True,
                total_files=len(files),
                dependency_graph=self.dependency_graph
            )

        except Exception as e:
            logger.error(f"Failed to index repository architecture: {e}", exc_info=True)
            return RepoIndexResponse(
                success=False,
                total_files=0,
                dependency_graph={},
                error=f"Indexing failed: {str(e)}"
            )

    async def query_repository(self, query_text: str, top_k: int = 3) -> RepoQueryResponse:
        """
        Queries codebase structure. Fetches relevant file nodes, traverses dependency links,
        extracts contents to fit inside context window limits, and returns synthesized LLM response.
        """
        if not self.file_nodes or self.index_vectors is None:
            return RepoQueryResponse(
                success=False,
                answer="Workspace not indexed. Click 'Index Project' inside Repo Map to construct database dependencies.",
                retrieved_files=[],
                dependency_subgraph={}
            )

        try:
            # 1. Embed query
            query_embs = await self.get_embeddings([query_text])
            query_vector = np.array(query_embs[0], dtype="float32")

            # 2. Retrieve top matching files
            matched_indices = []
            if FAISS_AVAILABLE and self.faiss_index is not None:
                qv = np.expand_dims(query_vector, axis=0)
                _, indices = self.faiss_index.search(qv, top_k)
                matched_indices = [idx for idx in indices[0] if 0 <= idx < len(self.vector_to_file)]
            else:
                diff = self.index_vectors - query_vector
                distances = np.linalg.norm(diff, axis=1)
                matched_indices = np.argsort(distances)[:top_k].tolist()

            retrieved_files = [self.vector_to_file[idx] for idx in matched_indices]

            # 3. Traverse dependency graph: pull in directly related neighbor files
            subgraph_files = set(retrieved_files)
            for f in retrieved_files:
                deps = self.dependency_graph.get(f, [])
                for d in deps:
                    subgraph_files.add(d)

            # Retrieve incoming dependency matches too (files that import retrieved files)
            for parent, children in self.dependency_graph.items():
                for child in children:
                    if child in retrieved_files:
                        subgraph_files.add(parent)

            # Keep context window safe by limiting subgraph file count to 8
            subgraph_list = list(subgraph_files)[:8]

            # Build dependency subgraph mapping
            dependency_subgraph = {}
            for f in subgraph_list:
                # filter out dependencies not present in our subgraph selection to keep map readable
                local_deps = [d for d in self.dependency_graph.get(f, []) if d in subgraph_list]
                dependency_subgraph[f] = local_deps

            # 4. Load content of these matching files
            context_blocks = []
            for f_rel in subgraph_list:
                filepath = os.path.join(self.workspace_path, f_rel)
                if os.path.exists(filepath) and os.path.isfile(filepath):
                    try:
                        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                            code_content = f.read()
                        
                        # Trim code if file exceeds 300 lines to preserve LLM token context limits
                        lines = code_content.split("\n")
                        if len(lines) > 300:
                            code_content = "\n".join(lines[:300]) + "\n... [Code truncated for context space]"
                            
                        context_blocks.append(
                            f"--- File Node: {f_rel} ---\n"
                            f"Imports/Dependencies: {', '.join(self.dependency_graph.get(f_rel, []))}\n"
                            f"Classes/Methods: {self.file_nodes[f_rel]['summary']}\n"
                            f"Source Snippet:\n{code_content}"
                        )
                    except Exception as e:
                        logger.warning(f"Could not load content for context: {filepath}: {e}")

            context_str = "\n\n".join(context_blocks)

            system_instruction = (
                "You are an expert AI Software Architect. You possess structural understanding of the repository code.\n"
                "You are given a query and a set of relevant files, definitions, and dependencies matching the search query.\n"
                "Explain the codebase structure, execution flow, component roles, and answer questions accurately.\n"
                "Use the provided module details to give concrete references. Format snippets with markdown."
            )

            prompt = (
                f"User Question: {query_text}\n\n"
                f"Relevant Workspace Dependency Subgraph Context:\n"
                f"{context_str}\n\n"
                f"Provide a detailed architectural and logic design explanation."
            )

            if self.configured:
                model = genai.GenerativeModel(
                    model_name="gemini-1.5-flash",
                    system_instruction=system_instruction,
                    generation_config={"temperature": 0.3}
                )
                response = await model.generate_content_async(prompt)
                answer = response.text.strip()
            else:
                answer = (
                    "**[Mock Repo Map Mode]** Gemini API is not configured.\n\n"
                    f"Successfully mapped repository query. Evaluated **{len(subgraph_list)} files** in active subgraph context:\n"
                    + "\n".join(f"- `{f}`" for f in retrieved_files) +
                    "\n\nSet `GEMINI_API_KEY` to query live structural analysis."
                )

            return RepoQueryResponse(
                success=True,
                answer=answer,
                retrieved_files=retrieved_files,
                dependency_subgraph=dependency_subgraph
            )

        except Exception as e:
            logger.error(f"Repo understanding query failed: {e}", exc_info=True)
            return RepoQueryResponse(
                success=False,
                answer="An error occurred during codebase context query processing.",
                retrieved_files=[],
                dependency_subgraph={},
                error=str(e)
            )

# Global service instance
repo_understanding_service = RepoUnderstandingService()
