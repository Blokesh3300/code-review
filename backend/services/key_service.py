import os
from cryptography.fernet import Fernet
import google.generativeai as genai
from groq import Groq
from backend.utils.logger import logger

ENCRYPTION_KEY = os.getenv(
    "ENCRYPTION_KEY", 
    "eX96vMv0BfU1D4Qx9Rz-67_B4N2wL4G27n9A6g4V5U4="
)

# Enforce secure credentials in production mode
if os.getenv("ENV_MODE", "development").lower() == "production":
    if ENCRYPTION_KEY == "eX96vMv0BfU1D4Qx9Rz-67_B4N2wL4G27n9A6g4V5U4=":
        logger.critical("CRITICAL SECURITY ERROR: Default ENCRYPTION_KEY is active in production mode!")
        raise RuntimeError("Insecure ENCRYPTION_KEY config fallback active in production.")

class KeyService:
    def __init__(self):
        try:
            self.fernet = Fernet(ENCRYPTION_KEY.encode("utf-8"))
        except Exception as e:
            logger.critical(f"Failed to initialize Fernet encryption cipher: {e}")
            # Generate fallback key for testing safety to prevent system crash
            fallback_key = Fernet.generate_key()
            self.fernet = Fernet(fallback_key)

    def encrypt_key(self, raw_key: str) -> str:
        """
        Encrypts key using Fernet symmetric encryption cipher.
        """
        return self.fernet.encrypt(raw_key.strip().encode("utf-8")).decode("utf-8")

    def decrypt_key(self, encrypted_key: str) -> str:
        """
        Decrypts Fernet encrypted API key.
        """
        return self.fernet.decrypt(encrypted_key.encode("utf-8")).decode("utf-8")

    def mask_key(self, raw_key: str) -> str:
        """
        Masks API key for safe UI return (e.g. gsk_...xxxx).
        """
        k = raw_key.strip()
        if len(k) <= 8:
            return "****"
        return f"{k[:4]}...{k[-4:]}"

    def validate_api_key(self, provider: str, api_key: str) -> bool:
        """
        Runs a mock API request using the submitted key to check validation.
        Returns True if key is valid, else False.
        """
        p = provider.lower().strip()
        k = api_key.strip()
        
        if p == "gemini":
            try:
                # Configure temporary genai client
                genai.configure(api_key=k)
                # Call models listing (very fast, cheap API call)
                for _ in genai.list_models():
                    break
                logger.info("Submitted Gemini API key is valid.")
                return True
            except Exception as e:
                logger.warning(f"Submitted Gemini API key validation failed: {e}")
                return False
                
        elif p == "groq":
            try:
                # Construct Groq client
                client = Groq(api_key=k)
                # Call models listing to check token validation
                client.models.list()
                logger.info("Submitted Groq API key is valid.")
                return True
            except Exception as e:
                logger.warning(f"Submitted Groq API key validation failed: {e}")
                return False
                
        else:
            logger.error(f"Unknown key provider validation request: {provider}")
            return False

    async def get_user_key(self, db, user_id, provider: str):
        """
        Retrieves and decrypts the saved API key for the user/provider.
        """
        from backend.models.database import UserAPIKey
        from sqlalchemy import select
        
        query = select(UserAPIKey).where(
            UserAPIKey.user_id == user_id,
            UserAPIKey.provider == provider.lower().strip()
        )
        result = await db.execute(query)
        record = result.scalars().first()
        if record:
            try:
                return self.decrypt_key(record.encrypted_key)
            except Exception as e:
                logger.error(f"Failed to decrypt user key for {provider}: {e}")
        return None

# Global instance
key_service = KeyService()

