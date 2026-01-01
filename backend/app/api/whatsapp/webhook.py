"""WhatsApp webhook endpoint for receiving messages."""
from fastapi import APIRouter, Request, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.services.whatsapp import whatsapp_service
from app.services.job_service import JobService
from app.services.storage import storage_service
from app.services.validation import validation_service, ValidationError
from app.services.state_machine import StateMachine
from app.models.job import JobState
from pypdf import PdfReader
import img2pdf
from PIL import Image
import io
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/whatsapp", tags=["WhatsApp"])


async def process_media_message(
    phone_number: str,
    media_url: str,
    media_content_type: str
):
    """
    Background task to process incoming media message.
    
    Args:
        phone_number: Sender phone number
        media_url: URL to media file
        media_content_type: MIME type
    """
    db = SessionLocal()
    
    try:
        # Download media
        media_data = await whatsapp_service.download_media(media_url)
        if not media_data:
            logger.error("Failed to download media")
            return
        
        # Validate file size
        file_size = len(media_data)
        try:
            validation_service.validate_file_size(file_size)
        except ValidationError as e:
            logger.error(f"File size validation failed: {e}")
            # TODO: Send error message to user
            return
        
        # Convert to PDF based on content type
        pdf_data = None
        
        if "pdf" in media_content_type.lower():
            pdf_data = media_data
        elif "image" in media_content_type.lower():
            # Convert image to PDF
            try:
                pdf_data = img2pdf.convert(media_data)
            except Exception as e:
                logger.error(f"Failed to convert image to PDF: {e}")
                return
        else:
            logger.error(f"Unsupported media type: {media_content_type}")
            return
        
        # Count pages
        try:
            pdf_reader = PdfReader(io.BytesIO(pdf_data))
            page_count = len(pdf_reader.pages)
        except Exception as e:
            logger.error(f"Failed to read PDF: {e}")
            return
        
        # Validate page count
        try:
            validation_service.validate_page_count(page_count)
        except ValidationError as e:
            logger.error(f"Page count validation failed: {e}")
            # TODO: Send error message to user
            return
        
        # Upload to storage
        file_sha256 = storage_service.calculate_sha256(pdf_data)
        object_key = f"uploads/{file_sha256}.pdf"
        storage_service.upload_file(pdf_data, object_key)
        
        # Create job
        job_service = JobService(db)
        job = job_service.create_job(
            file_url=object_key,
            page_count=page_count,
            filename="document.pdf",
            file_sha256=file_sha256,
            file_size_bytes=file_size
        )
        
        # Generate preview (async in background)
        try:
            preview_key = storage_service.generate_preview(pdf_data, object_key)
            job.preview_url = preview_key
            db.commit()
        except Exception as e:
            logger.error(f"Failed to generate preview: {e}")
        
        # Transition to READY
        state_machine = StateMachine(db)
        state_machine.transition(job, JobState.READY)
        
        # Send pickup code to user
        whatsapp_service.send_pickup_code(
            phone_number,
            job.pickup_code,
            page_count
        )
        
        logger.info(f"Processed message from {phone_number}, created job {job.job_id}")
        
    except Exception as e:
        logger.error(f"Error processing media message: {e}")
    finally:
        db.close()


@router.post("/webhook")
async def whatsapp_webhook(
    request: Request,
    background_tasks: BackgroundTasks
):
    """
    Receive incoming WhatsApp messages from Twilio.
    
    This endpoint:
    1. Validates Twilio signature (TODO)
    2. Handles incoming messages with media
    3. Creates job and generates pickup code
    4. Sends code back to user
    """
    # Parse form data
    form_data = await request.form()
    
    # Extract relevant fields
    from_number = form_data.get("From", "")
    message_sid = form_data.get("MessageSid", "")
    num_media = int(form_data.get("NumMedia", "0"))
    
    logger.info(f"Received webhook: from={from_number}, sid={message_sid}, media={num_media}")
    
    # Check if message has media
    if num_media > 0:
        # Get first media item
        media_url = form_data.get("MediaUrl0", "")
        media_content_type = form_data.get("MediaContentType0", "")
        
        # Process in background
        background_tasks.add_task(
            process_media_message,
            from_number,
            media_url,
            media_content_type
        )
        
        # Return 200 immediately to Twilio
        return {"status": "processing"}
    else:
        # No media, send help message
        logger.info(f"Received text message from {from_number}, ignoring")
        return {"status": "ok"}


@router.get("/webhook")
async def whatsapp_webhook_get():
    """Handle GET requests (used by some webhook verifications)."""
    return {"status": "ok"}

