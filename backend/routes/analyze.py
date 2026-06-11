import os
from fastapi import APIRouter, HTTPException
from backend.models.schemas import ProjectAnalysisRequest, ProjectAnalysisResponse, StaticAnalysisResponse
from backend.services.analysis_service import analysis_service
from backend.services.static_analysis_service import static_analysis_service
from backend.utils.logger import logger

router = APIRouter(prefix="/api/analyze", tags=["Analysis"])

# Base workspace constraint for security (restricts analysis to the project root directory)
PROJECT_WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

@router.post("/repository", response_model=ProjectAnalysisResponse)
async def analyze_project_repository(request: ProjectAnalysisRequest):
    """
    Scans a local repository folder structure, analyzes architectural quality, naming conventions,
    duplicate files, heavy modules, circular dependencies, and calculates codebase health scores.
    """
    logger.info(f"Received repository analysis request for target path: {request.path}")
    
    # Resolve target directory absolute path
    target_abs_path = os.path.abspath(request.path)
    workspace_abs_path = os.path.abspath(PROJECT_WORKSPACE_ROOT)
    
    # Security check: confinement validation to ensure target path lies within project directory workspace
    if not target_abs_path.startswith(workspace_abs_path):
        logger.warning(f"Confinement breach attempt detected. Path: {request.path}")
        raise HTTPException(
            status_code=403,
            detail="Forbidden: Analysis is restricted to files within the project workspace directory."
        )
        
    if not os.path.isdir(target_abs_path):
        raise HTTPException(
            status_code=400,
            detail="The target path is not a valid directory or does not exist."
        )

    # Perform analysis
    response = analysis_service.analyze_repository(target_abs_path)
    return response

@router.post("/static", response_model=StaticAnalysisResponse)
async def analyze_project_static(request: ProjectAnalysisRequest):
    """
    Triggers code linters (pylint, bandit, eslint, checkstyle, cppcheck) or built-in fallback parsers
    on the target repository path and returns a single merged static findings report.
    """
    logger.info(f"Received static analysis request for target path: {request.path}")
    
    # Resolve target directory absolute path
    target_abs_path = os.path.abspath(request.path)
    workspace_abs_path = os.path.abspath(PROJECT_WORKSPACE_ROOT)
    
    # Security check: confinement validation to ensure target path lies within project directory workspace
    if not target_abs_path.startswith(workspace_abs_path):
        logger.warning(f"Confinement breach attempt detected. Path: {request.path}")
        raise HTTPException(
            status_code=403,
            detail="Forbidden: Analysis is restricted to files within the project workspace directory."
        )
        
    if not os.path.exists(target_abs_path):
        raise HTTPException(
            status_code=400,
            detail="The target path does not exist."
        )

    # Perform static analysis
    response = static_analysis_service.analyze_path(target_abs_path)
    return response

