"""WhatsApp service using Twilio API."""
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException
from app.core.config import settings
from typing import Optional
import logging
import httpx

logger = logging.getLogger(__name__)


class WhatsAppService:
    """Handles WhatsApp messaging via Twilio."""
    
    def __init__(self):
        if settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN:
            self.client = Client(
                settings.TWILIO_ACCOUNT_SID,
                settings.TWILIO_AUTH_TOKEN
            )
            self.from_number = settings.TWILIO_WHATSAPP_FROM
            self.enabled = True
        else:
            logger.warning("Twilio credentials not configured, WhatsApp service disabled")
            self.client = None
            self.enabled = False
    
    def send_pickup_code(
        self,
        phone_number: str,
        pickup_code: str,
        page_count: int
    ) -> bool:
        """
        Send pickup code to user via WhatsApp.
        
        Args:
            phone_number: Recipient phone number (E.164 format preferred)
            pickup_code: 6-digit pickup code
            page_count: Number of pages in document
            
        Returns:
            True if sent successfully
        """
        if not self.enabled:
            logger.info(f"[MOCK] Would send code {pickup_code} to {phone_number}")
            return True
        
        # Ensure phone number has whatsapp: prefix
        to_number = phone_number if phone_number.startswith("whatsapp:") else f"whatsapp:{phone_number}"
        
        message_body = (
            f"📄 Your document is ready to print!\n\n"
            f"Pickup Code: *{pickup_code}*\n"
            f"Pages: {page_count}\n"
            f"Valid for: {settings.JOB_TTL_MINUTES} minutes\n\n"
            f"Enter this code at the kiosk to print your document."
        )
        
        try:
            message = self.client.messages.create(
                body=message_body,
                from_=self.from_number,
                to=to_number
            )
            
            logger.info(f"Sent pickup code {pickup_code} to {phone_number}, SID: {message.sid}")
            return True
            
        except TwilioRestException as e:
            logger.error(f"Failed to send WhatsApp message: {e}")
            return False
    
    def send_scan_document(
        self,
        phone_number: str,
        document_url: str,
        page_count: int
    ) -> bool:
        """
        Send scanned document to user via WhatsApp.
        
        Args:
            phone_number: Recipient phone number
            document_url: URL to scanned PDF
            page_count: Number of pages scanned
            
        Returns:
            True if sent successfully
        """
        if not self.enabled:
            logger.info(f"[MOCK] Would send scan to {phone_number}")
            return True
        
        # Ensure phone number has whatsapp: prefix
        to_number = phone_number if phone_number.startswith("whatsapp:") else f"whatsapp:{phone_number}"
        
        message_body = (
            f"📄 Your scanned document ({page_count} pages)"
        )
        
        try:
            message = self.client.messages.create(
                body=message_body,
                from_=self.from_number,
                to=to_number,
                media_url=[document_url]
            )
            
            logger.info(f"Sent scan to {phone_number}, SID: {message.sid}")
            return True
            
        except TwilioRestException as e:
            logger.error(f"Failed to send scan via WhatsApp: {e}")
            return False
    
    async def download_media(self, media_url: str) -> Optional[bytes]:
        """
        Download media file from WhatsApp.
        
        Args:
            media_url: URL to media file
            
        Returns:
            File content as bytes or None if failed
        """
        try:
            # Add Twilio auth
            auth = (settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN) if self.enabled else None
            
            async with httpx.AsyncClient() as client:
                response = await client.get(media_url, auth=auth, timeout=30.0)
                response.raise_for_status()
                
                logger.info(f"Downloaded media from {media_url}, size: {len(response.content)} bytes")
                return response.content
                
        except Exception as e:
            logger.error(f"Failed to download media: {e}")
            return None


# Singleton instance
whatsapp_service = WhatsAppService()

