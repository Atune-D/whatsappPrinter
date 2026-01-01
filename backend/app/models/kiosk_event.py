from sqlalchemy import Column, String, DateTime, Text, JSON
from sqlalchemy.sql import func
from app.models.job import Base


class KioskEvent(Base):
    """Kiosk event model for observability and audit logging."""
    __tablename__ = "kiosk_events"
    
    event_id = Column(String(36), primary_key=True)  # UUID
    kiosk_id = Column(String(64), nullable=False, index=True)
    job_id = Column(String(36), nullable=True, index=True)
    
    # Event type: heartbeat, print_started, print_failed, scan_started, etc.
    event_type = Column(String(64), nullable=False, index=True)
    
    # JSON payload with event-specific data
    payload_json = Column(JSON, nullable=True)
    
    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    
    # Optional message
    message = Column(Text, nullable=True)

