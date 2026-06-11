import os
import uuid
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Security, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.models.schemas import UserRegisterRequest, UserLoginRequest, ForgotPasswordRequest, ResetPasswordRequest, AuthResponse, UserProfileResponse
from backend.models.database import User
from backend.utils.db import get_db
from backend.services.auth_service import auth_service
from backend.utils.logger import logger

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
security = HTTPBearer()

async def get_current_user_optional(
    request: Request,
    db: AsyncSession = Depends(get_db)
) -> Optional[User]:
    """
    Optional dependency to fetch currently authenticated user if authorization header exists.
    Does not throw 401 on missing or invalid tokens. Also verifies token version matches.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    
    token = auth_header.split(" ", 1)[1].strip()
    payload = auth_service.verify_access_token(token)
    if not payload:
        return None
        
    user_id_str = payload.get("sub")
    token_version = payload.get("version")
    if not user_id_str or token_version is None:
        return None
        
    try:
        user_uuid = uuid.UUID(user_id_str)
    except ValueError:
        return None
        
    result = await db.execute(select(User).where(User.id == user_uuid))
    user = result.scalars().first()
    if not user or user.token_version != token_version:
        return None
    return user

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Security(security),
    db: AsyncSession = Depends(get_db)
) -> User:
    """
    Dependency to fetch the currently authenticated user from JWT.
    Validates token version claim to support secure logout / revocation.
    """
    token = credentials.credentials
    payload = auth_service.verify_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token or expired session.")
    
    user_id_str = payload.get("sub")
    token_version = payload.get("version")
    if not user_id_str or token_version is None:
        raise HTTPException(status_code=401, detail="Invalid authentication token payload.")
    
    try:
        user_uuid = uuid.UUID(user_id_str)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid authentication token payload.")
        
    result = await db.execute(select(User).where(User.id == user_uuid))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=401, detail="User account not found.")
    if user.token_version != token_version:
        raise HTTPException(status_code=401, detail="Session expired or logged out. Please log in again.")
    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Email verification required.")
    return user

@router.post("/register", response_model=AuthResponse)
async def register_user(request: UserRegisterRequest, req: Request, db: AsyncSession = Depends(get_db)):
    """
    Registers a new user, hashes password, and triggers simulated verification email.
    """
    logger.info(f"Registration request received for email: {request.email}")
    
    # Check if email is already taken
    existing_result = await db.execute(select(User).where(User.email == request.email.lower().strip()))
    if existing_result.scalars().first():
        raise HTTPException(status_code=400, detail="An account with this email address already exists.")
        
    # Hash password and check AUTH_MODE
    hashed_pwd = auth_service.hash_password(request.password)
    auth_mode = os.getenv("AUTH_MODE", "production").lower()
    is_verified = (auth_mode == "development")
    
    verification_token = None if is_verified else auth_service.generate_random_token()
    verification_token_created_at = None if is_verified else datetime.utcnow()
    
    # Create user
    new_user = User(
        email=request.email.lower().strip(),
        password_hash=hashed_pwd,
        is_verified=is_verified,
        verification_token=verification_token,
        verification_token_created_at=verification_token_created_at
    )
    
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    
    base_url = str(req.base_url)
    response_payload = {
        "success": True, 
        "message": "Registration successful. Please verify your email using the link sent to your email address."
    }
    
    if is_verified:
        response_payload["message"] = "Registration successful. Your account has been automatically verified."
        response_payload["auto_verified"] = True
    else:
        # Send real email verification only if not auto-verified
        await auth_service.send_verification_email(new_user.email, new_user.verification_token, base_url=base_url)
        
        if os.getenv("ENV_MODE", "development").lower() != "production":
            verification_link = f"{base_url.rstrip('/')}/api/auth/verify-email?token={new_user.verification_token}"
            response_payload["verification_url"] = verification_link
            response_payload["verification_token"] = new_user.verification_token
            
    return AuthResponse(**response_payload)


@router.get("/verify-email", response_class=HTMLResponse)
async def verify_email(token: str, db: AsyncSession = Depends(get_db)):
    """
    Activates user account using verification token link.
    """
    logger.info(f"Email verification request received with token: {token}")
    
    if not token:
        return HTMLResponse(
            content="""
            <html>
                <body style="font-family: sans-serif; background-color: #0b0f19; color: #f1f5f9; text-align: center; padding: 50px;">
                    <h1 style="color: #ef4444;">Verification Failed</h1>
                    <p>No token provided.</p>
                </body>
            </html>
            """,
            status_code=400
        )
    
    result = await db.execute(select(User).where(User.verification_token == token))
    user = result.scalars().first()
    
    if not user or user.verification_token != token:
        return HTMLResponse(
            content="""
            <html>
                <body style="font-family: sans-serif; background-color: #0b0f19; color: #f1f5f9; text-align: center; padding: 50px;">
                    <h1 style="color: #ef4444;">Verification Failed</h1>
                    <p>The verification link is invalid, expired, or has already been used.</p>
                </body>
            </html>
            """,
            status_code=400
        )
        
    # Check token expiration (24 hours)
    if user.verification_token_created_at:
        age = datetime.utcnow() - user.verification_token_created_at
        if age > timedelta(hours=24):
            return HTMLResponse(
                content="""
                <html>
                    <body style="font-family: sans-serif; background-color: #0b0f19; color: #f1f5f9; text-align: center; padding: 50px;">
                        <h1 style="color: #ef4444;">Verification Failed</h1>
                        <p>The verification link has expired (expired after 24 hours). Please request a new one.</p>
                    </body>
                </html>
                """,
                status_code=400
            )
        
    # Update verification status
    user.is_verified = True
    user.verification_token = None
    user.verification_token_created_at = None
    db.add(user)
    await db.commit()
    
    return HTMLResponse(
        content="""
        <html>
            <body style="font-family: sans-serif; background-color: #0b0f19; color: #f1f5f9; text-align: center; padding: 50px;">
                <h1 style="color: #10b981;">Email Verified Successfully!</h1>
                <p>Your account is now activated. You can close this window and log in to the application.</p>
            </body>
        </html>
        """
    )

@router.post("/resend-verification", response_model=AuthResponse)
async def resend_verification(request: ForgotPasswordRequest, req: Request, db: AsyncSession = Depends(get_db)):
    """
    Regenerates and resends email verification for the selected user.
    """
    logger.info(f"Resend verification requested for email: {request.email}")
    
    result = await db.execute(select(User).where(User.email == request.email.lower().strip()))
    user = result.scalars().first()
    
    if not user:
        return AuthResponse(
            success=True,
            message="If the email exists, a verification link has been sent to your email address."
        )
        
    if user.is_verified:
        return AuthResponse(
            success=True,
            message="This email is already verified. You can log in."
        )
        
    # Generate new token
    new_token = auth_service.generate_random_token()
    user.verification_token = new_token
    user.verification_token_created_at = datetime.utcnow()
    db.add(user)
    await db.commit()
    
    # Send real email verification
    base_url = str(req.base_url)
    await auth_service.send_verification_email(user.email, user.verification_token, base_url=base_url)
    
    response_payload = {
        "success": True,
        "message": "Verification link has been sent to your email address."
    }
    if os.getenv("ENV_MODE", "development").lower() != "production":
        verification_link = f"{base_url.rstrip('/')}/api/auth/verify-email?token={new_token}"
        response_payload["verification_url"] = verification_link
        response_payload["verification_token"] = new_token
        
    return AuthResponse(**response_payload)

@router.post("/login", response_model=AuthResponse)
async def login_user(request: UserLoginRequest, req: Request, db: AsyncSession = Depends(get_db)):
    """
    Authenticates email & password, returning a JWT token if verified.
    """
    logger.info(f"Login request received for email: {request.email}")
    
    result = await db.execute(select(User).where(User.email == request.email.lower().strip()))
    user = result.scalars().first()
    
    # 1. Check if user exists
    if not user:
        raise HTTPException(status_code=404, detail="Account not found")
        
    # 2. Check if account is locked
    if getattr(user, "is_locked", False):
        raise HTTPException(status_code=403, detail="Account locked. Please contact support.")
        
    # 3. Validate password — track failed attempts and lock after 5 failures
    MAX_FAILED_ATTEMPTS = 5
    if not auth_service.verify_password(request.password, user.password_hash):
        failed = getattr(user, "failed_login_attempts", 0) + 1
        user.failed_login_attempts = failed
        if failed >= MAX_FAILED_ATTEMPTS:
            user.is_locked = True
            db.add(user)
            await db.commit()
            logger.warning(f"Account locked after {failed} failed attempts: {user.email}")
            raise HTTPException(status_code=403, detail="Account locked due to too many failed login attempts. Please contact support.")
        db.add(user)
        await db.commit()
        remaining = MAX_FAILED_ATTEMPTS - failed
        raise HTTPException(status_code=400, detail=f"Invalid password. {remaining} attempt(s) remaining before account lockout.")
        
    # 4. Check if account is verified
    if not user.is_verified:
        detail_msg = "Account not verified"
        if os.getenv("ENV_MODE", "development").lower() != "production":
            base_url = str(req.base_url)
            verification_link = f"{base_url.rstrip('/')}/api/auth/verify-email?token={user.verification_token}"
            raise HTTPException(
                status_code=403,
                detail={
                    "message": detail_msg,
                    "verification_url": verification_link,
                    "verification_token": user.verification_token
                }
            )
        else:
            raise HTTPException(status_code=403, detail=detail_msg)
    
    # 5. Successful login — reset failed attempts counter
    if getattr(user, "failed_login_attempts", 0) > 0:
        user.failed_login_attempts = 0
        db.add(user)
        await db.commit()
        
    # Create JWT Access Token (includes token_version for revocation support)
    token_version = getattr(user, "token_version", 1)
    token = auth_service.create_access_token(user.id, token_version)
    return AuthResponse(
        success=True,
        token=token,
        message="Login successful."
    )


@router.post("/forgot-password", response_model=AuthResponse)
async def forgot_password(request: ForgotPasswordRequest, req: Request, db: AsyncSession = Depends(get_db)):
    """
    Generates password reset token and sends real reset link email.
    """
    logger.info(f"Forgot password requested for email: {request.email}")
    
    result = await db.execute(select(User).where(User.email == request.email.lower().strip()))
    user = result.scalars().first()
    
    if user:
        reset_token = auth_service.generate_random_token()
        user.reset_token = reset_token
        user.reset_token_created_at = datetime.utcnow()
        db.add(user)
        await db.commit()
        
        # Send real password reset email
        base_url = str(req.base_url)
        await auth_service.send_password_reset_email(user.email, user.reset_token, base_url=base_url)
        
    # Always return success to prevent user enumeration
    return AuthResponse(
        success=True,
        message="If the email exists, a password reset link has been sent to your email address."
    )

@router.post("/reset-password", response_model=AuthResponse)
async def reset_password(request: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    """
    Resets password using valid token link (1-hour expiry).
    Also revokes all active sessions and unlocks the account.
    """
    logger.info(f"Reset password request received with token: {request.token}")
    
    if not request.token:
        raise HTTPException(status_code=400, detail="Reset token is required.")
    
    result = await db.execute(select(User).where(User.reset_token == request.token))
    user = result.scalars().first()
    
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    
    # Enforce 1-hour reset token expiry
    if user.reset_token_created_at:
        age = datetime.utcnow() - user.reset_token_created_at
        if age > timedelta(hours=1):
            raise HTTPException(status_code=400, detail="Reset token has expired. Please request a new password reset.")
        
    # Update password and clear token
    hashed_pwd = auth_service.hash_password(request.new_password)
    user.password_hash = hashed_pwd
    user.reset_token = None
    user.reset_token_created_at = None
    # Revoke all active sessions by bumping token_version
    user.token_version = getattr(user, "token_version", 1) + 1
    # Unlock account and clear failed attempts
    user.is_locked = False
    user.failed_login_attempts = 0
    
    db.add(user)
    await db.commit()
    
    return AuthResponse(
        success=True,
        message="Password has been reset successfully. All previous sessions have been invalidated. You can now log in."
    )

@router.post("/logout", response_model=AuthResponse)
async def logout_user(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Securely logs out the user by incrementing token_version,
    immediately invalidating all active JWTs for this account.
    """
    logger.info(f"Logout request for user: {current_user.email}")
    current_user.token_version = getattr(current_user, "token_version", 1) + 1
    db.add(current_user)
    await db.commit()
    return AuthResponse(
        success=True,
        message="Logged out successfully. All sessions have been invalidated."
    )

@router.get("/me", response_model=UserProfileResponse)
async def get_profile(current_user: User = Depends(get_current_user)):
    """
    Protected endpoint to fetch current authenticated user profile.
    """
    return UserProfileResponse(
        success=True,
        id=str(current_user.id),
        email=current_user.email,
        is_verified=current_user.is_verified
    )
