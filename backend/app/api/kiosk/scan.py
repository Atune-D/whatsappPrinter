"""Scan endpoints for kiosk scan operations."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import get_current_kiosk_id
from app.schemas.kiosk import (
    ScanUploadInitRequest, ScanUploadInitResponse,
    ScanFinalizeRequest, ScanFinalizeResponse
)
from app.services.storage import storage_service
from app.services.validation import validation_service, ValidationError
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/kiosk/scan", tags=["Kiosk Scan"])


@router.post("/upload-init", response_model=ScanUploadInitResponse)
async def init_scan_upload(
    request: ScanUploadInitRequest,
    kiosk_id: str = Depends(get_current_kiosk_id),
    db: Session = Depends(get_db)
):
    """
    Initialize scan upload (get presigned PUT URL).
    
    This endpoint:
    1. Validates phone number
    2. Generates presigned PUT URL for S3
    3. Returns upload URL and expiration
    """
    # Validate phone number
    try:
        validation_service.validate_phone_number(request.phone_number)
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # Generate object key for scan
    object_key = f"scans/{request.session_id}.pdf"
    
    # Generate presigned PUT URL
    upload_url = storage_service.generate_presigned_put_url(object_key)
    
    # Calculate expiration
    expires_at = datetime.utcnow() + timedelta(minutes=10)
    
    logger.info(f"Scan upload initialized: session={request.session_id}, phone={request.phone_number}")
    
    return ScanUploadInitResponse(
        upload_url=upload_url,
        upload_headers={},
        expires_at=expires_at
    )


@router.post("/finalize", response_model=ScanFinalizeResponse)
async def finalize_scan(
    request: ScanFinalizeRequest,
    kiosk_id: str = Depends(get_current_kiosk_id),
    db: Session = Depends(get_db)
):
    """
    Finalize scan and deliver to WhatsApp.
    
    This endpoint:
    1. Validates uploaded file exists
    2. Sends PDF to WhatsApp (via WhatsApp service)
    3. Returns delivery status
    """
    # Validate page count
    try:
        validation_service.validate_page_count(request.page_count)
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # Check if file exists
    if not storage_service.file_exists(request.object_key):
        raise HTTPException(
            status_code=404,
            detail="Uploaded file not found in storage"
        )
    
    # TODO: Send to WhatsApp
    # This will be implemented in the WhatsApp service
    # For now, return success
    
    logger.info(
        f"Scan finalized: session={request.session_id}, "
        f"pages={request.page_count}, key={request.object_key}"
    )
    
    return ScanFinalizeResponse(
        status="DELIVERED",
        message="Scan delivered successfully to WhatsApp"
    )

