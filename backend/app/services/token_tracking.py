"""Token tracking service for preventing replay attacks."""
from app.core.redis import get_redis
from app.core.config import settings
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class TokenAlreadyUsedError(Exception):
    """Raised when a token has already been used."""
    pass


class TokenTrackingService:
    """Manages single-use tokens using Redis."""
    
    def __init__(self):
        self.redis = get_redis()
    
    def mark_token_used(self, print_token: str, ttl_seconds: int = 300) -> bool:
        """
        Mark a print token as used.
        
        Args:
            print_token: The token to mark as used
            ttl_seconds: TTL for the tracking (default 5 minutes)
            
        Returns:
            True if marked (first use), False if already used
        """
        token_key = f"used_token:{print_token}"
        
        try:
            # Use SETNX to atomically set only if not exists
            was_first_use = self.redis.set(
                token_key,
                "1",
                nx=True,
                ex=ttl_seconds
            )
            
            if was_first_use:
                logger.info(f"Token marked as used: {print_token[:10]}...")
            else:
                logger.warning(f"Token already used: {print_token[:10]}...")
            
            return bool(was_first_use)
            
        except Exception as e:
            logger.error(f"Failed to mark token as used: {e}")
            # Fail safe: assume token was already used to prevent replay
            return False
    
    def is_token_used(self, print_token: str) -> bool:
        """
        Check if a token has already been used.
        
        Args:
            print_token: The token to check
            
        Returns:
            True if token has been used
        """
        token_key = f"used_token:{print_token}"
        return self.redis.exists(token_key) > 0
    
    def invalidate_token(self, print_token: str):
        """
        Manually invalidate a token (for cleanup or error cases).
        
        Args:
            print_token: The token to invalidate
        """
        token_key = f"used_token:{print_token}"
        self.redis.delete(token_key)
        logger.info(f"Token invalidated: {print_token[:10]}...")


# Singleton instance
token_tracking_service = TokenTrackingService()

