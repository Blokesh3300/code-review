import os
from fastapi import APIRouter, HTTPException
from backend.models.schemas import RepoIndexRequest, RepoIndexResponse, RepoQueryRequest, RepoQueryResponse
from backend.services.repo_understanding_service import repo_understanding_service
from backend.utils.logger import logger

router = APIRouter(prefix="/api/repo", tags=["Repository Understanding Engine"])

PROJECT_WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

@router.post("/index", response_model=RepoIndexResponse)
async def index_repository(request: RepoIndexRequest):
    """
    Parses definitions and dependencies to build codebase map index.
    """
    logger.info(f"Received Repo Map index request for path: {request.path}")
    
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
        logger.warning(f"Confinement breach attempt detected in Repo index. Path: {request.path}")
        raise HTTPException(
            status_code=403,
            detail="Forbidden: Indexing is restricted to folders within the project workspace temp or uploads directories."
        )
        
    if not os.path.isdir(target_abs_path):
        raise HTTPException(
            status_code=400,
            detail="The target path is not a valid directory or does not exist."
        )
 
    response = await repo_understanding_service.build_repo_index(target_abs_path)
    return response

@router.post("/query", response_model=RepoQueryResponse)
async def query_repository(request: RepoQueryRequest):
    """
    Queries codebase architecture, files and dependency subgraphs.
    """
    logger.info(f"Received Repo Map query: '{request.query}' with top_k={request.top_k}")
    
    response = await repo_understanding_service.query_repository(request.query, top_k=request.top_k)
    return response
