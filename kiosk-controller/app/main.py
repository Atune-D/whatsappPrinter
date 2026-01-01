"""Main FastAPI application for kiosk controller."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
from app.config import settings
from app.managers.print_manager import print_manager
from app.managers.scan_manager import scan_manager
from app.managers.device_monitor import device_monitor
from app.backend_client.client import backend_client
import asyncio
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Kiosk Controller Local API",
    description="Local API for kiosk hardware control",
    version="1.0.0"
)


# Request/Response models
class PrintStartRequest(BaseModel):
    job_id: str
    pickup_code: str
    print_token: str
    document_url: str
    cups_options: Dict[str, str]


class ScanCountRequest(BaseModel):
    source: str = "ADF"
    max_pages: Optional[int] = None


class ScanStartRequest(BaseModel):
    mode: str  # SCAN_TO_WHATSAPP or COPY
    session_id: str
    phone_number: Optional[str] = None
    max_pages: Optional[int] = None


# Health endpoint
@app.get("/health")
async def health():
    """Health check."""
    return {"status": "ok"}


# Device status
@app.get("/devices/status")
async def get_device_status():
    """Get printer and scanner status."""
    printer_status = device_monitor.check_printer_status()
    scanner_status = device_monitor.check_scanner_status()
    queue_depth = device_monitor.get_queue_depth()
    
    return {
        "printer": printer_status,
        "scanner": scanner_status,
        "queue_depth": queue_depth
    }


# Print endpoints
@app.post("/print/start")
async def start_print(request: PrintStartRequest):
    """Start printing a job."""
    try:
        local_print_id = await print_manager.start_print(
            job_id=request.job_id,
            pickup_code=request.pickup_code,
            print_token=request.print_token,
            document_url=request.document_url,
            cups_options=request.cups_options
        )
        
        return {
            "local_print_id": local_print_id,
            "status": "STARTED"
        }
        
    except Exception as e:
        logger.error(f"Failed to start print: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/print/status/{local_print_id}")
async def get_print_status(local_print_id: str):
    """Get print status."""
    status = print_manager.get_print_status(local_print_id)
    
    if not status:
        raise HTTPException(status_code=404, detail="Print job not found")
    
    return status


# Scan endpoints
@app.post("/scan/count")
async def count_scan_pages(request: ScanCountRequest):
    """Pre-scan to count pages."""
    try:
        result = await scan_manager.count_pages(
            source=request.source,
            max_pages=request.max_pages
        )
        return result
        
    except Exception as e:
        logger.error(f"Failed to count pages: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/scan/start")
async def start_scan(request: ScanStartRequest):
    """Start scan operation."""
    try:
        local_scan_id = await scan_manager.start_scan(
            mode=request.mode,
            session_id=request.session_id,
            phone_number=request.phone_number,
            max_pages=request.max_pages
        )
        
        return {
            "local_scan_id": local_scan_id,
            "status": "STARTED"
        }
        
    except Exception as e:
        logger.error(f"Failed to start scan: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/scan/status/{local_scan_id}")
async def get_scan_status(local_scan_id: str):
    """Get scan status."""
    status = scan_manager.get_scan_status(local_scan_id)
    
    if not status:
        raise HTTPException(status_code=404, detail="Scan job not found")
    
    return status


# Heartbeat task
async def heartbeat_task():
    """Background task to send heartbeat to backend."""
    while True:
        try:
            await asyncio.sleep(settings.HEARTBEAT_INTERVAL_SECONDS)
            
            # Retry any pending results
            sent_count = await backend_client.retry_pending_results()
            if sent_count > 0:
                logger.info(f"Sent {sent_count} pending print results")
            
            # Send heartbeat
            printer_status = device_monitor.check_printer_status()
            scanner_status = device_monitor.check_scanner_status()
            queue_depth = device_monitor.get_queue_depth()
            
            await backend_client.send_heartbeat(
                printer_status=printer_status,
                scanner_status=scanner_status,
                queue_depth=queue_depth
            )
            
            logger.debug("Heartbeat sent")
            
        except Exception as e:
            logger.error(f"Heartbeat failed: {e}")


@app.on_event("startup")
async def startup_event():
    """Application startup."""
    logger.info("Starting Kiosk Controller")
    
    # Start heartbeat task
    asyncio.create_task(heartbeat_task())


@app.on_event("shutdown")
async def shutdown_event():
    """Application shutdown."""
    logger.info("Shutting down Kiosk Controller")

