from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from typing import Optional, List
import json
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.schemas import CodeReviewRequest, CodeReviewResponse
from backend.services.gemini_service import gemini_service
from backend.services.groq_service import groq_service
from backend.utils.helpers import save_uploaded_file, read_file_content, is_allowed_file
from backend.utils.logger import logger
from backend.utils.db import get_db
from backend.routes.auth import get_current_user_optional
from backend.models.database import User
from backend.services.key_service import key_service
from backend.services.multi_agent_service import multi_agent_service

router = APIRouter(prefix="/api/review", tags=["Review"])

@router.post("/code", response_model=CodeReviewResponse)
async def review_raw_code(
    request: CodeReviewRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """
    Submits raw code for review using Gemini or Groq.
    """
    logger.info(f"Received raw code review request for provider: {request.model_provider}")
    
    # Retrieve user key if authenticated
    user_key = None
    if current_user:
        user_key = await key_service.get_user_key(db, current_user.id, request.model_provider)
        
    if request.review_mode == "multi_agent":
        response = await multi_agent_service.review_code(
            code=request.code,
            language=request.language,
            rules=request.rules,
            model_provider=request.model_provider,
            api_key=user_key
        )
    elif request.model_provider.lower() == "gemini":
        response = await gemini_service.review_code(
            code=request.code, 
            language=request.language, 
            rules=request.rules,
            api_key=user_key
        )
    elif request.model_provider.lower() == "groq":
        response = await groq_service.review_code(
            code=request.code, 
            language=request.language, 
            rules=request.rules,
            api_key=user_key
        )
    else:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid model provider '{request.model_provider}'. Must be 'gemini' or 'groq'."
        )
        
    return response

@router.post("/file", response_model=CodeReviewResponse)
async def review_uploaded_file(
    file: UploadFile = File(...),
    rules_json: Optional[str] = Form(None),
    model_provider: str = Form("gemini"),
    review_mode: str = Form("single"),
    language: Optional[str] = Form(None),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """
    Submits a file upload for review using Gemini or Groq.
    """
    logger.info(f"Received file review request: {file.filename} using {model_provider} in mode {review_mode}")
    
    if not is_allowed_file(file.filename):
        raise HTTPException(
            status_code=400,
            detail="File type not supported. Allowed formats include standard code files."
        )

    # Safely save file to uploads folder
    try:
        temp_filepath = save_uploaded_file(file, "uploads")
        code_content = read_file_content(temp_filepath)
    except Exception as e:
        logger.error(f"Failed to process file upload: {e}")
        raise HTTPException(status_code=500, detail=f"File processing failed: {str(e)}")

    # Parse rules if present
    rules = None
    if rules_json:
        try:
            rules = json.loads(rules_json)
        except json.JSONDecodeError:
            logger.warning("Failed to parse custom rules JSON")

    # Deduce language if not explicitly provided
    detected_lang = language or (file.filename.rsplit(".", 1)[1] if "." in file.filename else None)

    # Retrieve user key if authenticated
    user_key = None
    if current_user:
        user_key = await key_service.get_user_key(db, current_user.id, model_provider)

    # Perform review
    if review_mode == "multi_agent":
        response = await multi_agent_service.review_code(
            code=code_content,
            language=detected_lang,
            rules=rules,
            model_provider=model_provider,
            api_key=user_key
        )
    elif model_provider.lower() == "gemini":
        response = await gemini_service.review_code(
            code=code_content, 
            language=detected_lang, 
            rules=rules,
            api_key=user_key
        )
    elif model_provider.lower() == "groq":
        response = await groq_service.review_code(
            code=code_content, 
            language=detected_lang, 
            rules=rules,
            api_key=user_key
        )
    else:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid model provider '{model_provider}'. Must be 'gemini' or 'groq'."
        )
        
    return response
