"""Security utilities for authentication and token management."""
from jose import JWTError, jwt
from datetime import datetime, timedelta
from app.core.config import settings
from typing import Optional, Dict, Any
from fastapi import HTTPException, Security, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import logging

logger = logging.getLogger(__name__)

security = HTTPBearer()


class SecurityService:
    """Handles JWT generation and validation."""
    
    @staticmethod
    def create_kiosk_token(kiosk_id: str, expires_delta: timedelta = None) -> str:
        """
        Create JWT token for kiosk authentication.
        
        Args:
            kiosk_id: Kiosk identifier
            expires_delta: Token expiration time
            
        Returns:
            JWT token string
        """
        if expires_delta is None:
            expires_delta = timedelta(days=365)  # Long-lived token
        
        expire = datetime.utcnow() + expires_delta
        
        to_encode = {
            "sub": kiosk_id,
            "type": "kiosk",
            "exp": expire
        }
        
        encoded_jwt = jwt.encode(
            to_encode,
            settings.JWT_SECRET_KEY,
            algorithm="HS256"
        )
        
        return encoded_jwt
    
    @staticmethod
    def create_print_token(
        job_id: str,
        kiosk_id: str,
        expires_delta: timedelta = None
    ) -> str:
        """
        Create single-use print token.
        
        Args:
            job_id: Job identifier
            kiosk_id: Kiosk identifier
            expires_delta: Token expiration (default 5 minutes)
            
        Returns:
            JWT token string
        """
        if expires_delta is None:
            expires_delta = timedelta(minutes=settings.SIGNED_URL_TTL_MINUTES)
        
        expire = datetime.utcnow() + expires_delta
        
        to_encode = {
            "sub": job_id,
            "kiosk_id": kiosk_id,
            "type": "print",
            "exp": expire
        }
        
        encoded_jwt = jwt.encode(
            to_encode,
            settings.JWT_SECRET_KEY,
            algorithm="HS256"
        )
        
        return encoded_jwt
    
    @staticmethod
    def verify_token(token: str) -> Dict[str, Any]:
        """
        Verify and decode JWT token.
        
        Args:
            token: JWT token string
            
        Returns:
            Token payload
            
        Raises:
            HTTPException: If token is invalid or expired
        """
        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=["HS256"]
            )
            return payload
        except JWTError as e:
            logger.error(f"Token validation failed: {e}")
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token"
            )
    
    @staticmethod
    def get_current_kiosk(
        credentials: HTTPAuthorizationCredentials = Security(security)
    ) -> str:
        """
        Dependency to get current kiosk ID from bearer token.
        
        Args:
            credentials: HTTP authorization credentials
            
        Returns:
            Kiosk ID
            
        Raises:
            HTTPException: If token is invalid
        """
        token = credentials.credentials
        payload = SecurityService.verify_token(token)
        
        if payload.get("type") != "kiosk":
            raise HTTPException(
                status_code=403,
                detail="Invalid token type"
            )
        
        kiosk_id = payload.get("sub")
        if not kiosk_id:
            raise HTTPException(
                status_code=401,
                detail="Invalid token payload"
            )
        
        return kiosk_id


# Singleton instance
security_service = SecurityService()


# Dependency for route protection
async def get_current_kiosk_id(
    credentials: HTTPAuthorizationCredentials = Security(security)
) -> str:
    """FastAPI dependency for kiosk authentication."""
    return security_service.get_current_kiosk(credentials)

