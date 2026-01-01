"""Distributed locking service using Redis for concurrency control."""
from app.core.redis import get_redis
from app.core.config import settings
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class LockAcquisitionError(Exception):
    """Raised when lock cannot be acquired."""
    pass


class LockService:
    """Manages distributed locks using Redis SETNX."""
    
    def __init__(self):
        self.redis = get_redis()
    
    def acquire_code_lock(
        self,
        pickup_code: str,
        kiosk_id: str,
        ttl_seconds: Optional[int] = None
    ) -> bool:
        """
        Acquire exclusive lock on pickup code for a kiosk.
        
        Args:
            pickup_code: The pickup code to lock
            kiosk_id: ID of kiosk acquiring lock
            ttl_seconds: Lock TTL (default from settings)
            
        Returns:
            True if lock acquired, False if already locked
        """
        lock_key = f"lock:code:{pickup_code}"
        ttl = ttl_seconds or settings.CODE_CLAIM_LOCK_TTL_SECONDS
        
        try:
            # Try to set the lock (NX = only if not exists)
            acquired = self.redis.set(
                lock_key,
                kiosk_id,
                nx=True,
                ex=ttl
            )
            
            if acquired:
                logger.info(f"Lock acquired for code {pickup_code} by kiosk {kiosk_id}")
            else:
                current_holder = self.redis.get(lock_key)
                logger.warning(
                    f"Lock for code {pickup_code} already held by {current_holder}, "
                    f"requested by {kiosk_id}"
                )
            
            return bool(acquired)
            
        except Exception as e:
            logger.error(f"Failed to acquire lock: {e}")
            return False
    
    def release_code_lock(self, pickup_code: str, kiosk_id: str) -> bool:
        """
        Release lock on pickup code (only if owned by this kiosk).
        
        Args:
            pickup_code: The pickup code to unlock
            kiosk_id: ID of kiosk releasing lock
            
        Returns:
            True if lock released, False if not owned
        """
        lock_key = f"lock:code:{pickup_code}"
        
        try:
            # Lua script for atomic check-and-delete
            lua_script = """
            if redis.call("get", KEYS[1]) == ARGV[1] then
                return redis.call("del", KEYS[1])
            else
                return 0
            end
            """
            
            result = self.redis.eval(lua_script, 1, lock_key, kiosk_id)
            
            if result:
                logger.info(f"Lock released for code {pickup_code} by kiosk {kiosk_id}")
            
            return bool(result)
            
        except Exception as e:
            logger.error(f"Failed to release lock: {e}")
            return False
    
    def is_locked(self, pickup_code: str) -> bool:
        """
        Check if pickup code is currently locked.
        
        Args:
            pickup_code: The pickup code to check
            
        Returns:
            True if locked
        """
        lock_key = f"lock:code:{pickup_code}"
        return self.redis.exists(lock_key) > 0
    
    def get_lock_holder(self, pickup_code: str) -> Optional[str]:
        """
        Get the kiosk ID that holds the lock.
        
        Args:
            pickup_code: The pickup code to check
            
        Returns:
            Kiosk ID or None if not locked
        """
        lock_key = f"lock:code:{pickup_code}"
        return self.redis.get(lock_key)


# Singleton instance
lock_service = LockService()

