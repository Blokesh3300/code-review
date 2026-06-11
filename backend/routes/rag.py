import os
from fastapi import APIRouter, HTTPException
from backend.models.schemas import RAGIndexRequest, RAGIndexResponse, RAGQueryRequest, RAGQueryResponse
from backend.services.rag_service import rag_service
from backend.utils.logger import logger

router = APIRouter(prefix="/api/rag", tags=["RAG Code Companion"])

# Base workspace constraint for security
PROJECT_WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

@router.post("/index", response_model=RAGIndexResponse)
async def index_workspace(request: RAGIndexRequest):
    """
    Scans, chunks, embeds, and indexes a local workspace directory using FAISS.
    """
    logger.info(f"Received RAG index request for target path: {request.path}")
    
    # Resolve target directory absolute path
    target_abs_path = os.path.abspath(request.path)
    temp_dir_abs = os.path.abspath(os.path.join(PROJECT_WORKSPACE_ROOT, "temp"))
    uploads_dir_abs = os.path.abspath(os.path.join(PROJECT_WORKSPACE_ROOT, "uploads"))
    
    # Security check: confinement validation to ensure target path lies within project directory workspace
    is_allowed = (
        target_abs_path.startswith(temp_dir_abs) or 
        target_abs_path.startswith(uploads_dir_abs) or
        (os.getenv("ENV_MODE", "development").lower() != "production" and target_abs_path.startswith(os.path.abspath(PROJECT_WORKSPACE_ROOT)))
    )
    if not is_allowed:
        logger.warning(f"Confinement breach attempt detected in RAG index. Path: {request.path}")
        raise HTTPException(
            status_code=403,
            detail="Forbidden: Indexing is restricted to folders within the project workspace temp or uploads directories."
        )
        
    if not os.path.isdir(target_abs_path):
        raise HTTPException(
            status_code=400,
            detail="The target path is not a valid directory or does not exist."
        )

    response = await rag_service.build_index(target_abs_path)
    return response

@router.post("/query", response_model=RAGQueryResponse)
async def query_workspace(request: RAGQueryRequest):
    """
    Queries the indexed codebase using Retrieval-Augmented Generation (RAG).
    Returns synthesized answer and matched code chunks.
    """
    logger.info(f"Received RAG query: '{request.query}' with top_k={request.top_k}")
    
    response = await rag_service.ask(request.query, top_k=request.top_k)
    return response
