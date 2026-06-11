from fastapi import APIRouter, HTTPException, Depends
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.schemas import CodeRewriteRequest, CodeRewriteResponse
from backend.services.gemini_service import gemini_service
from backend.services.groq_service import groq_service
from backend.utils.logger import logger
from backend.utils.db import get_db
from backend.routes.auth import get_current_user_optional
from backend.models.database import User
from backend.services.key_service import key_service

router = APIRouter(prefix="/api/rewrite", tags=["Rewrite"])

@router.post("/code", response_model=CodeRewriteResponse)
async def rewrite_raw_code(
    request: CodeRewriteRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """
    Submits source code and instructions for rewrite/refactor.
    """
    logger.info(f"Received raw code rewrite request for provider: {request.model_provider}")
    
    # Retrieve user key if authenticated
    user_key = None
    if current_user:
        user_key = await key_service.get_user_key(db, current_user.id, request.model_provider)
        
    if request.model_provider.lower() == "gemini":
        response = await gemini_service.rewrite_code(
            code=request.code,
            instructions=request.instructions,
            language=request.language,
            api_key=user_key,
            is_second_pass=False
        )
    elif request.model_provider.lower() == "groq":
        response = await groq_service.rewrite_code(
            code=request.code,
            instructions=request.instructions,
            language=request.language,
            api_key=user_key,
            is_second_pass=False
        )
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid model provider '{request.model_provider}'. Must be 'gemini' or 'groq'."
        )
        
    # Compare similarity between original and rewritten code
    import difflib
    
    first_pass_similarity = 0.0
    if response.success and response.rewritten_code:
        if response.rewritten_code != "No significant improvements found":
            try:
                first_pass_similarity = difflib.SequenceMatcher(a=request.code, b=response.rewritten_code).ratio()
            except Exception as e:
                logger.error(f"First pass similarity check failed: {e}")
        else:
            first_pass_similarity = 0.0
            
    if response.success and first_pass_similarity > 0.95:
        logger.info("First pass similarity > 95%. Triggering second rewrite pass focused on bugs, optimizations, and security.")
        if request.model_provider.lower() == "gemini":
            response = await gemini_service.rewrite_code(
                code=request.code,
                instructions=request.instructions,
                language=request.language,
                api_key=user_key,
                is_second_pass=True
            )
        elif request.model_provider.lower() == "groq":
            response = await groq_service.rewrite_code(
                code=request.code,
                instructions=request.instructions,
                language=request.language,
                api_key=user_key,
                is_second_pass=True
            )
            
        # Check similarity of second attempt
        second_pass_similarity = 0.0
        if response.success and response.rewritten_code:
            if response.rewritten_code != "No significant improvements found":
                try:
                    second_pass_similarity = difflib.SequenceMatcher(a=request.code, b=response.rewritten_code).ratio()
                except Exception as e:
                    logger.error(f"Second pass similarity check failed: {e}")
            else:
                second_pass_similarity = 0.0
        else:
            second_pass_similarity = 1.0
            
        if second_pass_similarity > 0.95:
            logger.info("Second pass similarity still > 95%. Returning 'No significant improvements found'.")
            response.rewritten_code = "No significant improvements found"
            response.explanation = "No significant improvements found"
            response.changes_made = []
            response.bugs_fixed = []
            response.optimizations = []
            
    return response

