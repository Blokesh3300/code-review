import os
import jwt
import bcrypt
import secrets
from datetime import datetime, timedelta
from typing import Optional
from backend.utils.logger import logger

JWT_SECRET = os.getenv("JWT_SECRET", "super-secret-key-change-in-production")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

# Enforce secure credentials in production mode
if os.getenv("ENV_MODE", "development").lower() == "production":
    if JWT_SECRET == "super-secret-key-change-in-production":
        logger.critical("CRITICAL SECURITY ERROR: Default JWT_SECRET is active in production mode!")
        raise RuntimeError("Insecure JWT_SECRET config fallback active in production.")

class AuthService:
    def hash_password(self, password: str) -> str:
        """
        Hash password using bcrypt.
        """
        salt = bcrypt.gensalt()
        hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
        return hashed.decode("utf-8")

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """
        Verify plain password matches the hashed password.
        """
        try:
            return bcrypt.checkpw(
                plain_password.encode("utf-8"), 
                hashed_password.encode("utf-8")
            )
        except Exception as e:
            logger.error(f"Password verification error: {e}")
            return False

    def create_access_token(self, user_id: str, token_version: int) -> str:
        """
        Generate a JWT access token for user including a session version.
        """
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        payload = {
            "sub": str(user_id),
            "version": token_version,
            "exp": expire
        }
        return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

    def verify_access_token(self, token: str) -> Optional[dict]:
        """
        Decodes and verifies a JWT token. Returns decoded payload if valid, else None.
        """
        try:
            return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        except jwt.ExpiredSignatureError:
            logger.warning("Token expired signature.")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid token signature: {e}")
            return None

    def generate_random_token(self) -> str:
        """
        Generates secure verification or reset token.
        """
        return secrets.token_urlsafe(32)

    async def send_verification_email(self, email: str, token: str, base_url: str = "http://localhost:8000"):
        """
        Sends verification email to the user.
        """
        if base_url.endswith("/"):
            base_url = base_url[:-1]
        verification_link = f"{base_url}/api/auth/verify-email?token={token}"
        
        subject = "Activate Your Account - AI Code Reviewer"
        html_content = f"""
        <html>
            <body style="font-family: sans-serif; background-color: #0b0f19; color: #f1f5f9; padding: 30px; border-radius: 8px;">
                <div style="max-width: 600px; margin: 0 auto; background-color: #111827; padding: 20px; border: 1px solid #1f2937; border-radius: 8px;">
                    <h2 style="color: #10b981; text-align: center;">Welcome to AI Code Reviewer</h2>
                    <p>Thank you for registering. Please activate your account by verifying your email address.</p>
                    <div style="text-align: center; margin: 30px 0;">
                        <a href="{verification_link}" style="background-color: #10b981; color: #ffffff; padding: 12px 24px; text-decoration: none; border-radius: 4px; font-weight: bold; display: inline-block;">Verify Email Address</a>
                    </div>
                    <p style="font-size: 12px; color: #9ca3af; text-align: center;">If the button doesn't work, copy and paste this link into your browser:<br>{verification_link}</p>
                </div>
            </body>
        </html>
        """
        from backend.utils.email import send_email
        await send_email(email, subject, html_content)

    async def send_password_reset_email(self, email: str, token: str, base_url: str = "http://localhost:8000"):
        """
        Sends password reset link email.
        """
        if base_url.endswith("/"):
            base_url = base_url[:-1]
        reset_link = f"{base_url}/api/auth/reset-password?token={token}"
        
        subject = "Reset Your Password - AI Code Reviewer"
        html_content = f"""
        <html>
            <body style="font-family: sans-serif; background-color: #0b0f19; color: #f1f5f9; padding: 30px; border-radius: 8px;">
                <div style="max-width: 600px; margin: 0 auto; background-color: #111827; padding: 20px; border: 1px solid #1f2937; border-radius: 8px;">
                    <h2 style="color: #ef4444; text-align: center;">Reset Your Password</h2>
                    <p>We received a request to reset your password. If you didn't request this, you can ignore this email.</p>
                    <div style="text-align: center; margin: 30px 0;">
                        <a href="{reset_link}" style="background-color: #ef4444; color: #ffffff; padding: 12px 24px; text-decoration: none; border-radius: 4px; font-weight: bold; display: inline-block;">Reset Password</a>
                    </div>
                    <p style="font-size: 12px; color: #9ca3af; text-align: center;">If the button doesn't work, copy and paste this link into your browser:<br>{reset_link}</p>
                </div>
            </body>
        </html>
        """
        from backend.utils.email import send_email
        await send_email(email, subject, html_content)

# Global instance
auth_service = AuthService()
