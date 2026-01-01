"""Pydantic schemas for API requests and responses."""
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
from app.models.job import JobState


# Job schemas
class JobMetadata(BaseModel):
    """Job metadata response."""
    job_id: str
    pickup_code: str
    state: JobState
    filename: str
    page_count: int
    created_at: datetime
    expires_at: datetime
    upload_channel: str = "whatsapp"
    preview_url: Optional[str] = None
    is_warning: bool = False
    
    class Config:
        from_attributes = True


class LookupRequest(BaseModel):
    """Job lookup request."""
    pickup_code: str = Field(..., min_length=6, max_length=6)


class LookupResponse(BaseModel):
    """Job lookup response."""
    job: JobMetadata


class ConfirmPrintRequest(BaseModel):
    """Confirm print request."""
    pickup_code: str = Field(..., min_length=6, max_length=6)


class ConfirmPrintResponse(BaseModel):
    """Confirm print response."""
    print_token: str
    document_url: str
    cups_options: Dict[str, Any] = Field(default_factory=lambda: {
        "sides": "two-sided-long-edge",
        "ColorModel": "Gray",
        "media": "A4"
    })


class PrintResultRequest(BaseModel):
    """Print result report request."""
    status: str = Field(..., pattern="^(COMPLETED|FAILED)$")
    error_code: Optional[str] = None
    error_message: Optional[str] = None


# Heartbeat schemas
class DeviceStatus(BaseModel):
    """Device status."""
    status: str = Field(..., pattern="^(OK|OFFLINE|ERROR)$")
    message: Optional[str] = None


class HeartbeatRequest(BaseModel):
    """Kiosk heartbeat request."""
    kiosk_id: str
    timestamp: datetime
    printer: DeviceStatus
    scanner: DeviceStatus
    queue_depth: int = Field(..., ge=0)
    paper_level: Optional[str] = None
    ink_level: Optional[str] = None


# Scan schemas
class ScanUploadInitRequest(BaseModel):
    """Scan upload initialization request."""
    session_id: str
    phone_number: str


class ScanUploadInitResponse(BaseModel):
    """Scan upload initialization response."""
    upload_url: str
    upload_headers: Dict[str, str] = Field(default_factory=dict)
    expires_at: datetime


class ScanFinalizeRequest(BaseModel):
    """Scan finalize request."""
    session_id: str
    object_key: str
    page_count: int = Field(..., ge=1)


class ScanFinalizeResponse(BaseModel):
    """Scan finalize response."""
    status: str = Field(..., pattern="^(DELIVERED|FAILED)$")
    message: str


# Error response
class ErrorResponse(BaseModel):
    """Standard error response."""
    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None

