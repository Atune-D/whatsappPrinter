"""Validation service for file size, page count, and other limits."""
from app.core.config import settings
from typing import BinaryIO
import logging

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Raised when validation fails."""
    pass


class ValidationService:
    """Validates uploads and requests against configured limits."""
    
    @staticmethod
    def validate_file_size(file_size_bytes: int, max_mb: int = None) -> None:
        """
        Validate file size against limit.
        
        Args:
            file_size_bytes: File size in bytes
            max_mb: Maximum size in MB (default from settings)
            
        Raises:
            ValidationError: If file exceeds size limit
        """
        max_size_mb = max_mb or settings.MAX_FILE_SIZE_MB
        max_size_bytes = max_size_mb * 1024 * 1024
        
        if file_size_bytes > max_size_bytes:
            raise ValidationError(
                f"File size ({file_size_bytes / 1024 / 1024:.1f}MB) "
                f"exceeds maximum allowed size ({max_size_mb}MB)"
            )
        
        logger.debug(f"File size validated: {file_size_bytes / 1024 / 1024:.1f}MB")
    
    @staticmethod
    def validate_page_count(page_count: int, max_pages: int = None) -> None:
        """
        Validate page count against limit.
        
        Args:
            page_count: Number of pages
            max_pages: Maximum pages (default from settings)
            
        Raises:
            ValidationError: If page count exceeds limit
        """
        max_count = max_pages or settings.MAX_PAGE_COUNT
        
        if page_count > max_count:
            raise ValidationError(
                f"Page count ({page_count}) exceeds maximum allowed ({max_count})"
            )
        
        if page_count < 1:
            raise ValidationError("Page count must be at least 1")
        
        logger.debug(f"Page count validated: {page_count}")
    
    @staticmethod
    def validate_pickup_code(pickup_code: str) -> None:
        """
        Validate pickup code format.
        
        Args:
            pickup_code: Pickup code to validate
            
        Raises:
            ValidationError: If code format is invalid
        """
        if not pickup_code:
            raise ValidationError("Pickup code cannot be empty")
        
        if len(pickup_code) != 6:
            raise ValidationError("Pickup code must be exactly 6 characters")
        
        if not pickup_code.isdigit():
            raise ValidationError("Pickup code must contain only digits")
    
    @staticmethod
    def validate_phone_number(phone_number: str) -> None:
        """
        Basic phone number validation.
        
        Args:
            phone_number: Phone number to validate
            
        Raises:
            ValidationError: If phone number format is invalid
        """
        if not phone_number:
            raise ValidationError("Phone number cannot be empty")
        
        # Remove common formatting characters
        cleaned = phone_number.replace("+", "").replace("-", "").replace(" ", "").replace("(", "").replace(")", "")
        
        if not cleaned.isdigit():
            raise ValidationError("Phone number must contain only digits and formatting characters")
        
        if len(cleaned) < 10 or len(cleaned) > 15:
            raise ValidationError("Phone number must be between 10 and 15 digits")


# Singleton instance
validation_service = ValidationService()

