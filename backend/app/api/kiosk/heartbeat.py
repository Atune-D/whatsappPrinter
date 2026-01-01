"""Kiosk heartbeat endpoint."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import get_current_kiosk_id
from app.core.redis import get_redis
from app.schemas.kiosk import HeartbeatRequest
from app.models.kiosk_event import KioskEvent
import uuid
import json
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/kiosk", tags=["Kiosk"])


@router.post("/heartbeat")
async def heartbeat(
    request: HeartbeatRequest,
    kiosk_id: str = Depends(get_current_kiosk_id),
    db: Session = Depends(get_db)
):
    """
    Receive kiosk heartbeat with device status.
    
    This endpoint:
    1. Logs heartbeat event
    2. Updates kiosk status cache in Redis
    3. Can be used for monitoring dashboard
    """
    # Verify kiosk_id matches token
    if request.kiosk_id != kiosk_id:
        logger.warning(f"Kiosk ID mismatch: token={kiosk_id}, request={request.kiosk_id}")
    
    # Log event
    event = KioskEvent(
        event_id=str(uuid.uuid4()),
        kiosk_id=kiosk_id,
        event_type="heartbeat",
        payload_json={
            "printer": request.printer.model_dump(),
            "scanner": request.scanner.model_dump(),
            "queue_depth": request.queue_depth,
            "paper_level": request.paper_level,
            "ink_level": request.ink_level,
            "timestamp": request.timestamp.isoformat()
        },
        message="Heartbeat received"
    )
    
    db.add(event)
    db.commit()
    
    # Update status cache in Redis
    redis = get_redis()
    status_key = f"kiosk_status:{kiosk_id}"
    status_data = {
        "last_seen": request.timestamp.isoformat(),
        "printer_status": request.printer.status,
        "scanner_status": request.scanner.status,
        "queue_depth": request.queue_depth
    }
    redis.setex(status_key, 300, json.dumps(status_data))  # 5 minute TTL
    
    logger.debug(f"Heartbeat from kiosk {kiosk_id}")
    
    return {"status": "ok"}

