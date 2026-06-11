import os
import json
import hashlib
import struct
import random
import numpy as np
from typing import List, Tuple, Optional, Dict
import google.generativeai as genai
from backend.utils.logger import logger
from backend.utils.zip_handler import get_project_files
from backend.models.schemas import RAGChunkInfo, RAGQueryResponse, RAGIndexResponse

try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    logger.warning("FAISS library not found. Falling back to NumPy-based vector similarity search.")

class RAGService:
    def __init__(self):
        """
        Initializes the RAG service.
        """
        self.api_key = os.getenv("GEMINI_API_KEY")
        self.configured = False
        if self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.configured = True
            except Exception as e:
                logger.error(f"Failed to configure Gemini SDK in RAGService: {e}")
                
        # In-memory store for indexed data
        self.chunks_store: List[dict] = []
        self.index_vectors: Optional[np.ndarray] = None
        self.faiss_index = None

    def _generate_mock_embedding(self, text: str) -> List[float]:
        """
        Generate deterministic mock embeddings (768 dimensions) based on SHA256 hashing.
        """
        h = hashlib.sha256(text.encode('utf-8')).digest()
        seed = struct.unpack(">I", h[:4])[0]
        rng = random.Random(seed)
        return [rng.uniform(-0.1, 0.1) for _ in range(768)]

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for a list of texts in batches.
        """
        if not self.configured:
            return [self._generate_mock_embedding(t) for t in texts]

        embeddings = []
        batch_size = 100
        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i:i + batch_size]
            try:
                # Synchronous API wrapper called in an async method
                response = genai.embed_content(
                    model="models/text-embedding-004",
                    contents=batch_texts,
                    task_type="retrieval_document"
                )
                if isinstance(response, dict):
                    batch_embeddings = response.get("embedding", [])
                else:
                    batch_embeddings = getattr(response, "embedding", [])
                embeddings.extend(batch_embeddings)
            except Exception as e:
                logger.error(f"Error calling Gemini Embeddings API for batch {i}: {e}")
                # Fallback to mock embeddings for this batch to prevent pipeline failure
                embeddings.extend([self._generate_mock_embedding(t) for t in batch_texts])

        return embeddings

    def chunk_file(self, filepath: str, rel_path: str, chunk_size: int = 100, overlap: int = 20) -> List[dict]:
        """
        Splits a text file into overlapping chunks.
        """
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
        except Exception as e:
            logger.error(f"Failed to read file {filepath} for chunking: {e}")
            return []

        chunks = []
        total_lines = len(lines)
        if total_lines == 0:
            return []

        start = 0
        chunk_idx = 0
        while start < total_lines:
            end = min(start + chunk_size, total_lines)
            chunk_lines = lines[start:end]
            content = "".join(chunk_lines)

            chunks.append({
                "file_path": rel_path,
                "content": content,
                "start_line": start + 1,
                "end_line": end,
                "chunk_index": chunk_idx
            })
            chunk_idx += 1
            if end == total_lines:
                break
            start += (chunk_size - overlap)

        return chunks

    async def build_index(self, dir_path: str) -> RAGIndexResponse:
        """
        Scans a repository directory, chunks code files, generates embeddings,
        and constructs the FAISS/NumPy search index.
        """
        logger.info(f"RAGService: Building index for path {dir_path}")
        if not os.path.exists(dir_path) or not os.path.isdir(dir_path):
            return RAGIndexResponse(success=False, total_files=0, total_chunks=0, error="Invalid directory path")

        try:
            files = get_project_files(dir_path)
            if not files:
                return RAGIndexResponse(success=True, total_files=0, total_chunks=0)

            # Chunk all files
            all_chunks = []
            for file in files:
                rel_path = os.path.relpath(file, dir_path).replace("\\", "/")
                # Skip files larger than 1MB to optimize memory and speed
                if os.path.getsize(file) > 1024 * 1024:
                    logger.warning(f"RAGService: Skipping indexing for large file {rel_path} (>1MB)")
                    continue
                file_chunks = self.chunk_file(file, rel_path)
                all_chunks.extend(file_chunks)

            logger.info(f"RAGService: Created {len(all_chunks)} chunks from {len(files)} files")
            if not all_chunks:
                return RAGIndexResponse(success=True, total_files=len(files), total_chunks=0)

            # Generate embeddings
            contents_to_embed = [c["content"] for c in all_chunks]
            embeddings = await self.get_embeddings(contents_to_embed)

            # Convert to numpy array
            self.index_vectors = np.array(embeddings, dtype="float32")
            self.chunks_store = all_chunks

            # Setup index
            dimension = self.index_vectors.shape[1]
            if FAISS_AVAILABLE:
                self.faiss_index = faiss.IndexFlatL2(dimension)
                self.faiss_index.add(self.index_vectors)
                logger.info(f"RAGService: Configured FAISS L2 index with {len(all_chunks)} vectors.")
            else:
                self.faiss_index = None
                logger.info(f"RAGService: Configured NumPy similarity store with {len(all_chunks)} vectors.")

            return RAGIndexResponse(
                success=True,
                total_files=len(files),
                total_chunks=len(all_chunks)
            )

        except Exception as e:
            logger.error(f"Failed to build workspace index: {e}", exc_info=True)
            return RAGIndexResponse(
                success=False,
                total_files=0,
                total_chunks=0,
                error=f"Index construction failed: {str(e)}"
            )

    async def query(self, query_text: str, top_k: int = 5) -> List[RAGChunkInfo]:
        """
        Searches the index for top-k similar code chunks matching query_text.
        """
        if not self.chunks_store or self.index_vectors is None:
            logger.warning("Query received but index is empty. Run build_index first.")
            return []

        # Generate query embedding
        query_embs = await self.get_embeddings([query_text])
        query_vector = np.array(query_embs[0], dtype="float32")

        retrieved = []
        
        # FAISS search
        if FAISS_AVAILABLE and self.faiss_index is not None:
            # Query vector must be shape (1, dimension)
            qv = np.expand_dims(query_vector, axis=0)
            distances, indices = self.faiss_index.search(qv, top_k)
            for dist, idx in zip(distances[0], indices[0]):
                if idx < 0 or idx >= len(self.chunks_store):
                    continue
                chunk = self.chunks_store[idx]
                retrieved.append(RAGChunkInfo(
                    file_path=chunk["file_path"],
                    content=chunk["content"],
                    start_line=chunk["start_line"],
                    end_line=chunk["end_line"],
                    score=float(dist)
                ))
        # NumPy fallback (Euclidean Distance search)
        else:
            diff = self.index_vectors - query_vector
            distances = np.linalg.norm(diff, axis=1)
            # Find indices of the smallest distances
            top_indices = np.argsort(distances)[:top_k]
            for idx in top_indices:
                chunk = self.chunks_store[idx]
                retrieved.append(RAGChunkInfo(
                    file_path=chunk["file_path"],
                    content=chunk["content"],
                    start_line=chunk["start_line"],
                    end_line=chunk["end_line"],
                    score=float(distances[idx])
                ))

        return retrieved

    async def ask(self, query_text: str, top_k: int = 5) -> RAGQueryResponse:
        """
        Retrieves relevant chunks and sends them to Gemini for an augmented response.
        """
        try:
            chunks = await self.query(query_text, top_k=top_k)
            if not chunks:
                return RAGQueryResponse(
                    success=True,
                    answer="The codebase index is currently empty. Please trigger workspace indexing first to search context.",
                    retrieved_chunks=[]
                )

            # Build a prompt containing context
            context_blocks = []
            for idx, chunk in enumerate(chunks):
                context_blocks.append(
                    f"--- Chunk #{idx+1} | File: {chunk.file_path} (Lines {chunk.start_line}-{chunk.end_line}) ---\n"
                    f"{chunk.content}"
                )

            context_str = "\n\n".join(context_blocks)

            system_instruction = (
                "You are an expert AI Code Companion with Retrieval-Augmented Generation capabilities.\n"
                "You will be given a question and a set of relevant source code chunks retrieved from the workspace.\n"
                "Answer the user's question accurately using the provided code context. Mention filenames and line ranges.\n"
                "If the context is insufficient or unrelated, use your general coding knowledge but specify that it wasn't found in the retrieved chunks.\n"
                "Format code snippets using standard markdown."
            )

            prompt = (
                f"User Question: {query_text}\n\n"
                f"Retrieved Code Context Chunks:\n"
                f"{context_str}\n\n"
                f"Provide a clear, detailed, and professional answer."
            )

            # Generate response
            if self.configured:
                model = genai.GenerativeModel(
                    model_name="gemini-1.5-flash",
                    system_instruction=system_instruction,
                    generation_config={"temperature": 0.3}
                )
                response = await model.generate_content_async(prompt)
                answer = response.text.strip()
            else:
                # Mock fallback answer
                answer = (
                    "**[Mock RAG Mode]** Gemini API is not configured.\n\n"
                    f"I successfully searched your indexed codebase and retrieved **{len(chunks)} relevant chunks**.\n"
                    "Below is a demo response summarizing what was matched:\n\n"
                    f"1. Matches were found in `{chunks[0].file_path}` around lines {chunks[0].start_line} to {chunks[0].end_line}.\n"
                    "Set `GEMINI_API_KEY` to enable live LLM synthesis over your code chunks."
                )

            return RAGQueryResponse(
                success=True,
                answer=answer,
                retrieved_chunks=chunks
            )

        except Exception as e:
            logger.error(f"RAG query generation failure: {e}", exc_info=True)
            return RAGQueryResponse(
                success=False,
                answer="An internal error occurred while generating the RAG answer.",
                retrieved_chunks=[],
                error=str(e)
            )

# Global service instance
rag_service = RAGService()
