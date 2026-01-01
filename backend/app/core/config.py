from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Database
    DATABASE_URL: str = "postgresql://kiosk_user:password@localhost:5432/kiosk_db"
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # S3/Object Storage
    S3_ENDPOINT: str = "http://localhost:9000"
    S3_BUCKET: str = "kiosk-files"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_REGION: str = "us-east-1"
    
    # Twilio WhatsApp
    TWILIO_ACCOUNT_SID: Optional[str] = None
    TWILIO_AUTH_TOKEN: Optional[str] = None
    TWILIO_WHATSAPP_FROM: str = "whatsapp:+14155238886"
    
    # Security
    JWT_SECRET_KEY: str = "change_this_to_a_random_secret_key_in_production"
    KIOSK_TOKEN_SALT: str = "change_this_salt_in_production"
    
    # Job Configuration
    JOB_TTL_MINUTES: int = 60
    SIGNED_URL_TTL_MINUTES: int = 5
    MAX_FILE_SIZE_MB: int = 50
    MAX_PAGE_COUNT: int = 100
    CODE_CLAIM_LOCK_TTL_SECONDS: int = 30
    
    # Rate Limiting
    RATE_LIMIT_WEBHOOK_PER_MINUTE: int = 10
    RATE_LIMIT_PHONE_PER_HOUR: int = 5
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

