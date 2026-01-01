"""Job management service."""
from sqlalchemy.orm import Session
from app.models.job import Job, JobState
from app.core.redis import get_redis
from app.core.config import settings
from typing import Optional
import uuid
import random
import string
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class JobService:
    """Manages job lifecycle operations."""
    
    def __init__(self, db: Session):
        self.db = db
        self.redis = get_redis()
    
    def create_job(
        self,
        file_url: str,
        page_count: int,
        filename: Optional[str] = None,
        file_sha256: Optional[str] = None,
        file_size_bytes: Optional[int] = None
    ) -> Job:
        """
        Create a new job with unique pickup code.
        
        Args:
            file_url: S3 object key
            page_count: Number of pages
            filename: Original filename
            file_sha256: SHA-256 hash
            file_size_bytes: File size in bytes
            
        Returns:
            Created job
        """
        # Generate unique pickup code
        pickup_code = self._generate_unique_code()
        
        # Calculate expiration
        expires_at = datetime.utcnow() + timedelta(minutes=settings.JOB_TTL_MINUTES)
        
        # Create job
        job = Job(
            job_id=str(uuid.uuid4()),
            pickup_code=pickup_code,
            state=JobState.CREATED,
            file_url=file_url,
            page_count=page_count,
            filename=filename,
            file_sha256=file_sha256,
            file_size_bytes=file_size_bytes,
            expires_at=expires_at
        )
        
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)
        
        # Store code mapping in Redis
        self._store_code_mapping(pickup_code, job.job_id)
        
        logger.info(f"Created job {job.job_id} with code {pickup_code}")
        
        return job
    
    def get_job_by_code(self, pickup_code: str) -> Optional[Job]:
        """
        Get job by pickup code.
        
        Args:
            pickup_code: Pickup code
            
        Returns:
            Job or None if not found
        """
        # Try Redis first (fast path)
        job_id = self.redis.get(f"code:{pickup_code}")
        
        if job_id:
            job = self.db.query(Job).filter(Job.job_id == job_id).first()
            if job:
                return job
        
        # Fallback to database (slower but handles Redis misses)
        job = self.db.query(Job).filter(Job.pickup_code == pickup_code).first()
        
        # Re-cache if found
        if job and not job.is_terminal():
            self._store_code_mapping(pickup_code, job.job_id)
        
        return job
    
    def get_job_by_id(self, job_id: str) -> Optional[Job]:
        """
        Get job by ID.
        
        Args:
            job_id: Job ID
            
        Returns:
            Job or None
        """
        return self.db.query(Job).filter(Job.job_id == job_id).first()
    
    def invalidate_code(self, pickup_code: str):
        """
        Invalidate pickup code in Redis.
        
        Args:
            pickup_code: Code to invalidate
        """
        self.redis.delete(f"code:{pickup_code}")
        logger.info(f"Invalidated code {pickup_code}")
    
    def _generate_unique_code(self, max_attempts: int = 10) -> str:
        """
        Generate unique 6-digit pickup code.
        
        Args:
            max_attempts: Maximum generation attempts
            
        Returns:
            Unique code
            
        Raises:
            RuntimeError: If unique code cannot be generated
        """
        for _ in range(max_attempts):
            code = ''.join(random.choices(string.digits, k=6))
            
            # Check if code already exists in database
            existing = self.db.query(Job).filter(Job.pickup_code == code).first()
            if not existing:
                return code
        
        raise RuntimeError("Failed to generate unique pickup code")
    
    def _store_code_mapping(self, pickup_code: str, job_id: str):
        """
        Store code to job_id mapping in Redis with TTL.
        
        Args:
            pickup_code: Pickup code
            job_id: Job ID
        """
        ttl_seconds = settings.JOB_TTL_MINUTES * 60
        self.redis.setex(
            f"code:{pickup_code}",
            ttl_seconds,
            job_id
        )

