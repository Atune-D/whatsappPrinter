from sqlalchemy import Column, String, Integer, DateTime, Enum as SQLEnum, Text, BigInteger
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from datetime import datetime, timedelta
from typing import Optional
import enum

Base = declarative_base()


class JobState(str, enum.Enum):
    """Job state enum matching the state machine."""
    CREATED = "CREATED"
    READY = "READY"
    AWAIT_CONFIRMATION = "AWAIT_CONFIRMATION"
    PRINTING = "PRINTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


class Job(Base):
    """Job model representing a print/scan job."""
    __tablename__ = "jobs"
    
    job_id = Column(String(36), primary_key=True)  # UUID
    pickup_code = Column(String(6), unique=True, nullable=False, index=True)
    state = Column(SQLEnum(JobState), nullable=False, default=JobState.CREATED, index=True)
    
    # File information
    file_url = Column(String(512), nullable=False)  # S3 object key or URL
    preview_url = Column(String(512), nullable=True)  # Preview image URL
    file_sha256 = Column(String(64), nullable=True)
    file_size_bytes = Column(BigInteger, nullable=True)
    page_count = Column(Integer, nullable=False)
    filename = Column(String(255), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Kiosk assignment
    kiosk_id = Column(String(64), nullable=True, index=True)
    
    # Error tracking
    error_code = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)
    
    # Metadata
    upload_channel = Column(String(32), default="whatsapp", nullable=False)
    
    def can_transition(self, to_state: JobState) -> bool:
        """Check if state transition is valid according to state machine."""
        valid_transitions = {
            JobState.CREATED: [JobState.READY, JobState.FAILED, JobState.EXPIRED],
            JobState.READY: [JobState.AWAIT_CONFIRMATION, JobState.EXPIRED, JobState.FAILED],
            JobState.AWAIT_CONFIRMATION: [JobState.PRINTING, JobState.EXPIRED, JobState.FAILED],
            JobState.PRINTING: [JobState.COMPLETED, JobState.FAILED],
            JobState.COMPLETED: [],  # Terminal state
            JobState.FAILED: [],  # Terminal state
            JobState.EXPIRED: [],  # Terminal state
        }
        
        return to_state in valid_transitions.get(self.state, [])
    
    def is_terminal(self) -> bool:
        """Check if job is in a terminal state."""
        return self.state in [JobState.COMPLETED, JobState.FAILED, JobState.EXPIRED]
    
    def is_expired(self) -> bool:
        """Check if job has expired based on TTL."""
        return datetime.utcnow() > self.expires_at

