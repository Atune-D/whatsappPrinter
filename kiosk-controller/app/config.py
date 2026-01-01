"""Kiosk controller configuration."""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Controller settings loaded from environment variables."""
    
    # Backend API
    BACKEND_URL: str = "http://localhost:8000"
    
    # Kiosk Identity
    KIOSK_ID: str = "kiosk_001"
    KIOSK_TOKEN: str = "your_token_here"
    
    # Hardware Mode
    PRINT_MODE: str = "mock"  # mock or cups
    SCAN_MODE: str = "mock"  # mock or sane
    
    # Hardware Configuration
    PRINTER_NAME: str = "default"
    SCANNER_DEVICE: str = "airscan:escl:HP_LaserJet:http://192.168.1.100/eSCL/"
    
    # Heartbeat
    HEARTBEAT_INTERVAL_SECONDS: int = 60
    
    # Cleanup
    CLEANUP_INTERVAL_MINUTES: int = 60
    MAX_DISK_USAGE_GB: int = 1
    
    # Retry Configuration
    MAX_RETRY_ATTEMPTS: int = 5
    RETRY_BASE_DELAY_SECONDS: int = 1
    
    # Temp directories
    TEMP_PRINT_DIR: str = "/tmp/kiosk-prints"
    TEMP_SCAN_DIR: str = "/tmp/kiosk-scans"
    MOCK_PRINT_DIR: str = "./printed"
    MOCK_SCAN_DIR: str = "./scans"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

