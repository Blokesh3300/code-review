import os
import shutil
import uuid
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.schemas import VideoReviewResponse
from backend.services.gemini_service import gemini_service
from backend.utils.video_handler import extract_video_keyframes
from backend.utils.logger import logger
from backend.utils.db import get_db
from backend.routes.auth import get_current_user_optional
from backend.models.database import User
from backend.services.key_service import key_service

router = APIRouter(prefix="/api/video", tags=["Video Review"])

# Define supported formats and limits
SUPPORTED_EXTENSIONS = {".mp4", ".mov", ".webm"}
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB

@router.post("/review", response_model=VideoReviewResponse)
async def review_video(
    file: UploadFile = File(...),
    interval_sec: float = Form(1.0),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """
    Upload a screen recording, extract keyframes, run OCR, and detect UI/UX/performance/accessibility issues.
    Supported formats: .mp4, .mov, .webm (Max size: 100MB)
    """
    logger.info(f"Received video review request: filename={file.filename}, interval={interval_sec}s")
    
    # Check extension
    filename = file.filename or "video"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported video format '{ext}'. Supported formats: {', '.join(SUPPORTED_EXTENSIONS)}"
        )
        
    # Check size if available in headers
    if file.size and file.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"Video file size exceeds maximum limit of 100MB."
        )

    # Initialize path variables for cleanup
    temp_video_path = None
    temp_frames_dir = None
    
    try:
        # Create temp folder structures if they don't exist
        os.makedirs("temp/uploads", exist_ok=True)
        os.makedirs("temp/frames", exist_ok=True)
        
        # Save video file
        unique_id = uuid.uuid4().hex
        temp_video_path = f"temp/uploads/{unique_id}{ext}"
        
        # Write file in chunks and monitor size
        size_counter = 0
        with open(temp_video_path, "wb") as buffer:
            while True:
                chunk = await file.read(1024 * 1024)  # 1MB chunks
                if not chunk:
                    break
                size_counter += len(chunk)
                if size_counter > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=400,
                        detail="Video file size exceeds maximum limit of 100MB."
                    )
                buffer.write(chunk)
                
        # Define directory for extracted frames
        temp_frames_dir = f"temp/frames/{unique_id}"
        
        # Extract keyframes
        extracted_frames = extract_video_keyframes(
            video_path=temp_video_path,
            output_dir=temp_frames_dir,
            interval_sec=interval_sec
        )
        
        # Send keyframes to Gemini Vision
        user_key = None
        if current_user:
            user_key = await key_service.get_user_key(db, current_user.id, "gemini")
            
        response = await gemini_service.review_video_frames(extracted_frames, api_key=user_key)
        return response
        
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(f"Error during video review pipeline: {e}", exc_info=True)
        return VideoReviewResponse(
            success=False,
            error=f"Video review pipeline failed: {str(e)}"
        )
    finally:
        # Cleanup
        if temp_video_path and os.path.exists(temp_video_path):
            try:
                os.remove(temp_video_path)
                logger.info(f"Cleaned up temp video: {temp_video_path}")
            except Exception as e:
                logger.error(f"Failed to remove temp video file {temp_video_path}: {e}")
                
        if temp_frames_dir and os.path.exists(temp_frames_dir):
            try:
                shutil.rmtree(temp_frames_dir)
                logger.info(f"Cleaned up temp frames directory: {temp_frames_dir}")
            except Exception as e:
                logger.error(f"Failed to remove temp frames dir {temp_frames_dir}: {e}")
