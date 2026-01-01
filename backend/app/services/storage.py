"""Storage service for S3-compatible object storage."""
import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from app.core.config import settings
from typing import BinaryIO, Optional
import hashlib
from PIL import Image
from pdf2image import convert_from_bytes
import io
import logging

logger = logging.getLogger(__name__)


class StorageService:
    """Handles file storage operations with S3-compatible storage."""
    
    def __init__(self):
        self.s3_client = boto3.client(
            's3',
            endpoint_url=settings.S3_ENDPOINT,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION,
            config=Config(signature_version='s3v4')
        )
        self.bucket = settings.S3_BUCKET
        self._ensure_bucket_exists()
    
    def _ensure_bucket_exists(self):
        """Create bucket if it doesn't exist."""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket)
        except ClientError:
            try:
                self.s3_client.create_bucket(Bucket=self.bucket)
                logger.info(f"Created S3 bucket: {self.bucket}")
            except ClientError as e:
                logger.error(f"Failed to create bucket: {e}")
    
    def upload_file(self, file_data: bytes, object_key: str) -> str:
        """
        Upload file to S3.
        
        Args:
            file_data: File content as bytes
            object_key: S3 object key (path)
            
        Returns:
            Object key
        """
        try:
            self.s3_client.put_object(
                Bucket=self.bucket,
                Key=object_key,
                Body=file_data
            )
            logger.info(f"Uploaded file to S3: {object_key}")
            return object_key
        except ClientError as e:
            logger.error(f"Failed to upload file: {e}")
            raise
    
    def generate_signed_url(self, object_key: str, expiry_minutes: Optional[int] = None) -> str:
        """
        Generate presigned URL for object download.
        
        Args:
            object_key: S3 object key
            expiry_minutes: URL expiry in minutes (default from settings)
            
        Returns:
            Presigned URL
        """
        expiry = expiry_minutes or settings.SIGNED_URL_TTL_MINUTES
        try:
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket, 'Key': object_key},
                ExpiresIn=expiry * 60
            )
            return url
        except ClientError as e:
            logger.error(f"Failed to generate signed URL: {e}")
            raise
    
    def generate_presigned_put_url(self, object_key: str, expiry_minutes: Optional[int] = None) -> str:
        """
        Generate presigned URL for object upload (for scan uploads).
        
        Args:
            object_key: S3 object key
            expiry_minutes: URL expiry in minutes
            
        Returns:
            Presigned PUT URL
        """
        expiry = expiry_minutes or settings.SIGNED_URL_TTL_MINUTES
        try:
            url = self.s3_client.generate_presigned_url(
                'put_object',
                Params={'Bucket': self.bucket, 'Key': object_key},
                ExpiresIn=expiry * 60
            )
            return url
        except ClientError as e:
            logger.error(f"Failed to generate presigned PUT URL: {e}")
            raise
    
    def generate_preview(self, pdf_data: bytes, object_key: str) -> str:
        """
        Generate preview image from first page of PDF.
        
        Args:
            pdf_data: PDF file content
            object_key: Object key for preview image
            
        Returns:
            Preview object key
        """
        try:
            # Convert first page to image
            images = convert_from_bytes(pdf_data, first_page=1, last_page=1, dpi=150)
            
            if not images:
                raise ValueError("Failed to extract page from PDF")
            
            # Resize and save as PNG
            img = images[0]
            img.thumbnail((800, 1200), Image.Resampling.LANCZOS)
            
            # Convert to bytes
            img_bytes = io.BytesIO()
            img.save(img_bytes, format='PNG', optimize=True)
            img_bytes.seek(0)
            
            # Upload preview
            preview_key = f"previews/{object_key}.png"
            self.upload_file(img_bytes.read(), preview_key)
            
            logger.info(f"Generated preview: {preview_key}")
            return preview_key
            
        except Exception as e:
            logger.error(f"Failed to generate preview: {e}")
            raise
    
    def delete_file(self, object_key: str):
        """
        Delete file from S3.
        
        Args:
            object_key: S3 object key
        """
        try:
            self.s3_client.delete_object(Bucket=self.bucket, Key=object_key)
            logger.info(f"Deleted file from S3: {object_key}")
        except ClientError as e:
            logger.error(f"Failed to delete file: {e}")
    
    def calculate_sha256(self, file_data: bytes) -> str:
        """
        Calculate SHA-256 hash of file.
        
        Args:
            file_data: File content as bytes
            
        Returns:
            SHA-256 hash as hex string
        """
        return hashlib.sha256(file_data).hexdigest()
    
    def get_file_size(self, file_data: bytes) -> int:
        """
        Get file size in bytes.
        
        Args:
            file_data: File content as bytes
            
        Returns:
            Size in bytes
        """
        return len(file_data)
    
    def file_exists(self, object_key: str) -> bool:
        """
        Check if file exists in S3.
        
        Args:
            object_key: S3 object key
            
        Returns:
            True if file exists
        """
        try:
            self.s3_client.head_object(Bucket=self.bucket, Key=object_key)
            return True
        except ClientError:
            return False


# Singleton instance
storage_service = StorageService()

