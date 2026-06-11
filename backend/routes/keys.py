from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.models.schemas import APIKeySaveRequest, APIKeyStatusResponse
from backend.models.database import User, UserAPIKey
from backend.routes.auth import get_current_user
from backend.utils.db import get_db
from backend.services.key_service import key_service
from backend.utils.logger import logger

router = APIRouter(prefix="/api/keys", tags=["API Keys"])

@router.post("", response_model=APIKeyStatusResponse)
async def save_user_api_key(
    request: APIKeySaveRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Validates a submitted Gemini or Groq API key, encrypts it,
    and saves/updates it in the database for the authenticated user.
    """
    provider = request.provider.lower().strip()
    if provider not in ["gemini", "groq"]:
        raise HTTPException(
            status_code=400, 
            detail="Unsupported provider. Only 'gemini' or 'groq' are allowed."
        )

    logger.info(f"Validating user submitted {provider} API key...")
    
    # 1. Validate key with provider before saving
    is_valid = key_service.validate_api_key(provider, request.api_key)
    if not is_valid:
        raise HTTPException(
            status_code=400,
            detail=f"Verification failed: The submitted key is not valid for {provider.capitalize()} API."
        )

    # 2. Encrypt key
    encrypted = key_service.encrypt_key(request.api_key)
    
    # 3. Check for existing key and update, or insert new one
    query = select(UserAPIKey).where(
        UserAPIKey.user_id == current_user.id,
        UserAPIKey.provider == provider
    )
    result = await db.execute(query)
    existing_key = result.scalars().first()
    
    if existing_key:
        logger.info(f"Updating existing {provider} API key record.")
        existing_key.encrypted_key = encrypted
        db.add(existing_key)
    else:
        logger.info(f"Creating new {provider} API key record.")
        new_key = UserAPIKey(
            user_id=current_user.id,
            provider=provider,
            encrypted_key=encrypted
        )
        db.add(new_key)
        
    await db.commit()
    
    # Return status with masked key
    masked = key_service.mask_key(request.api_key)
    return APIKeyStatusResponse(
        success=True,
        has_key=True,
        masked_key=masked
    )

@router.get("/{provider}", response_model=APIKeyStatusResponse)
async def check_user_api_key(
    provider: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Checks if the user has an API key stored for the provider,
    returning key presence status and the masked key string.
    """
    prov = provider.lower().strip()
    if prov not in ["gemini", "groq"]:
        raise HTTPException(
            status_code=400, 
            detail="Unsupported provider. Must be 'gemini' or 'groq'."
        )
        
    query = select(UserAPIKey).where(
        UserAPIKey.user_id == current_user.id,
        UserAPIKey.provider == prov
    )
    result = await db.execute(query)
    key_record = result.scalars().first()
    
    if not key_record:
        return APIKeyStatusResponse(
            success=True,
            has_key=False
        )
        
    try:
        decrypted = key_service.decrypt_key(key_record.encrypted_key)
        masked = key_service.mask_key(decrypted)
        return APIKeyStatusResponse(
            success=True,
            has_key=True,
            masked_key=masked
        )
    except Exception as e:
        logger.error(f"Error decrypting stored API key for user: {e}")
        return APIKeyStatusResponse(
            success=False,
            has_key=True,
            error="Failed to decrypt stored credentials."
        )

@router.delete("/{provider}", response_model=APIKeyStatusResponse)
async def delete_user_api_key(
    provider: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Deletes the saved API key for the selected provider from the database.
    """
    prov = provider.lower().strip()
    if prov not in ["gemini", "groq"]:
        raise HTTPException(
            status_code=400, 
            detail="Unsupported provider. Must be 'gemini' or 'groq'."
        )
        
    query = select(UserAPIKey).where(
        UserAPIKey.user_id == current_user.id,
        UserAPIKey.provider == prov
    )
    result = await db.execute(query)
    key_record = result.scalars().first()
    
    if not key_record:
        raise HTTPException(
            status_code=404, 
            detail=f"No API key record found for {provider}."
        )
        
    await db.delete(key_record)
    await db.commit()
    
    return APIKeyStatusResponse(
        success=True,
        has_key=False
    )
