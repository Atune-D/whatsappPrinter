"""Kiosk API endpoints for job operations."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import get_current_kiosk_id, security_service
from app.schemas.kiosk import (
    LookupRequest, LookupResponse, JobMetadata,
    ConfirmPrintRequest, ConfirmPrintResponse,
    PrintResultRequest, ErrorResponse
)
from app.services.job_service import JobService
from app.services.state_machine import StateMachine, InvalidStateTransitionError
from app.services.locks import lock_service
from app.services.token_tracking import token_tracking_service
from app.services.storage import storage_service
from app.models.job import JobState
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/kiosk/jobs", tags=["Kiosk Jobs"])


@router.post("/lookup", response_model=LookupResponse)
async def lookup_job(
    request: LookupRequest,
    kiosk_id: str = Depends(get_current_kiosk_id),
    db: Session = Depends(get_db)
):
    """
    Lookup job by pickup code.
    
    This endpoint:
    1. Acquires a distributed lock on the code
    2. Fetches job metadata
    3. Waits if preview is still generating (CREATED state)
    4. Transitions READY -> AWAIT_CONFIRMATION
    5. Attaches kiosk_id to job
    """
    job_service = JobService(db)
    state_machine = StateMachine(db)
    
    # Validate code format
    if len(request.pickup_code) != 6 or not request.pickup_code.isdigit():
        raise HTTPException(
            status_code=404,
            detail="Code not found"
        )
    
    # Try to acquire lock
    lock_acquired = lock_service.acquire_code_lock(request.pickup_code, kiosk_id)
    if not lock_acquired:
        holder = lock_service.get_lock_holder(request.pickup_code)
        raise HTTPException(
            status_code=409,
            detail=f"This code is already being processed by another kiosk"
        )
    
    # Get job
    job = job_service.get_job_by_code(request.pickup_code)
    if not job:
        lock_service.release_code_lock(request.pickup_code, kiosk_id)
        raise HTTPException(
            status_code=404,
            detail="Code not found"
        )
    
    # Check expiration
    if job.is_expired() or job.state == JobState.EXPIRED:
        lock_service.release_code_lock(request.pickup_code, kiosk_id)
        raise HTTPException(
            status_code=410,
            detail="This code has expired. Please resend your document via WhatsApp."
        )
    
    # Wait for preview if still in CREATED state
    # In production, this should be handled by async preview generation
    # For MVP, we assume preview is ready or return without it
    if job.state == JobState.CREATED:
        # TODO: Implement polling/waiting logic for async preview generation
        logger.warning(f"Job {job.job_id} still in CREATED state, preview may not be ready")
    
    # Transition to AWAIT_CONFIRMATION if in READY state
    if job.state == JobState.READY:
        job.kiosk_id = kiosk_id
        db.commit()
        state_machine.transition(job, JobState.AWAIT_CONFIRMATION, kiosk_id=kiosk_id)
    elif job.state != JobState.AWAIT_CONFIRMATION:
        lock_service.release_code_lock(request.pickup_code, kiosk_id)
        raise HTTPException(
            status_code=409,
            detail=f"Job is in {job.state.value} state and cannot be printed"
        )
    
    # Generate preview URL if available
    preview_url = None
    if job.preview_url:
        preview_url = storage_service.generate_signed_url(job.preview_url)
    
    # Build response
    job_metadata = JobMetadata(
        job_id=job.job_id,
        pickup_code=job.pickup_code,
        state=job.state,
        filename=job.filename or "document.pdf",
        page_count=job.page_count,
        created_at=job.created_at,
        expires_at=job.expires_at,
        upload_channel=job.upload_channel,
        preview_url=preview_url,
        is_warning=False  # Could add logic to warn if job is old
    )
    
    return LookupResponse(job=job_metadata)


@router.post("/{job_id}/confirm-print", response_model=ConfirmPrintResponse)
async def confirm_print(
    job_id: str,
    request: ConfirmPrintRequest,
    kiosk_id: str = Depends(get_current_kiosk_id),
    db: Session = Depends(get_db)
):
    """
    Confirm print after user preview.
    
    This endpoint:
    1. Validates job state is AWAIT_CONFIRMATION
    2. Validates kiosk_id matches
    3. Generates single-use print_token
    4. Returns signed document URL and print options
    """
    job_service = JobService(db)
    
    # Get job
    job = job_service.get_job_by_id(job_id)
    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )
    
    # Verify pickup code matches
    if job.pickup_code != request.pickup_code:
        raise HTTPException(
            status_code=403,
            detail="Invalid pickup code for this job"
        )
    
    # Verify kiosk_id matches
    if job.kiosk_id != kiosk_id:
        raise HTTPException(
            status_code=403,
            detail="This job is assigned to a different kiosk"
        )
    
    # Verify state
    if job.state != JobState.AWAIT_CONFIRMATION:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot confirm print: job is in {job.state.value} state"
        )
    
    # Check expiration
    if job.is_expired():
        raise HTTPException(
            status_code=410,
            detail="Job has expired"
        )
    
    # Generate print token
    print_token = security_service.create_print_token(job_id, kiosk_id)
    
    # Generate signed document URL
    document_url = storage_service.generate_signed_url(job.file_url)
    
    # Default CUPS options
    cups_options = {
        "sides": "two-sided-long-edge",
        "ColorModel": "Gray",
        "media": "A4"
    }
    
    logger.info(f"Print confirmed for job {job_id} by kiosk {kiosk_id}")
    
    return ConfirmPrintResponse(
        print_token=print_token,
        document_url=document_url,
        cups_options=cups_options
    )


@router.post("/{job_id}/print-result")
async def report_print_result(
    job_id: str,
    request: PrintResultRequest,
    kiosk_id: str = Depends(get_current_kiosk_id),
    db: Session = Depends(get_db)
):
    """
    Report print result from kiosk controller.
    
    This endpoint:
    1. Validates job belongs to kiosk
    2. Transitions to COMPLETED or FAILED
    3. Invalidates pickup code
    4. Triggers cleanup
    """
    job_service = JobService(db)
    state_machine = StateMachine(db)
    
    # Get job
    job = job_service.get_job_by_id(job_id)
    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )
    
    # Verify kiosk_id matches
    if job.kiosk_id != kiosk_id:
        raise HTTPException(
            status_code=403,
            detail="This job is assigned to a different kiosk"
        )
    
    # Ignore if already in terminal state (idempotency)
    if job.is_terminal():
        logger.info(f"Job {job_id} already in terminal state {job.state.value}, ignoring")
        return {"status": "ok", "message": "Job already in terminal state"}
    
    # Transition based on result
    target_state = JobState.COMPLETED if request.status == "COMPLETED" else JobState.FAILED
    
    try:
        state_machine.transition(
            job,
            target_state,
            kiosk_id=kiosk_id,
            error_code=request.error_code,
            error_message=request.error_message
        )
    except InvalidStateTransitionError as e:
        raise HTTPException(
            status_code=409,
            detail=str(e)
        )
    
    # Invalidate pickup code
    job_service.invalidate_code(job.pickup_code)
    
    # Release lock if any
    lock_service.release_code_lock(job.pickup_code, kiosk_id)
    
    logger.info(f"Print result reported for job {job_id}: {request.status}")
    
    return {"status": "ok", "message": "Result recorded"}

