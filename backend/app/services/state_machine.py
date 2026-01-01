"""State machine service for job state transitions."""
from sqlalchemy.orm import Session
from app.models.job import Job, JobState
from app.models.kiosk_event import KioskEvent
from typing import Optional
import uuid
from datetime import datetime


class InvalidStateTransitionError(Exception):
    """Raised when an invalid state transition is attempted."""
    pass


class StateMachine:
    """Manages job state transitions and ensures state machine rules."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def transition(
        self,
        job: Job,
        to_state: JobState,
        kiosk_id: Optional[str] = None,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None
    ) -> Job:
        """
        Transition job to a new state with validation.
        
        Args:
            job: The job to transition
            to_state: Target state
            kiosk_id: Optional kiosk ID for event logging
            error_code: Optional error code for FAILED state
            error_message: Optional error message
            
        Returns:
            Updated job
            
        Raises:
            InvalidStateTransitionError: If transition is not allowed
        """
        if not job.can_transition(to_state):
            raise InvalidStateTransitionError(
                f"Cannot transition from {job.state} to {to_state}"
            )
        
        old_state = job.state
        job.state = to_state
        
        # Set completed_at for terminal states
        if to_state in [JobState.COMPLETED, JobState.FAILED, JobState.EXPIRED]:
            job.completed_at = datetime.utcnow()
        
        # Set error fields for FAILED state
        if to_state == JobState.FAILED:
            job.error_code = error_code
            job.error_message = error_message
        
        self.db.commit()
        self.db.refresh(job)
        
        # Log state transition
        self._log_transition(
            job_id=job.job_id,
            kiosk_id=kiosk_id or job.kiosk_id,
            old_state=old_state,
            new_state=to_state,
            error_code=error_code
        )
        
        return job
    
    def _log_transition(
        self,
        job_id: str,
        kiosk_id: Optional[str],
        old_state: JobState,
        new_state: JobState,
        error_code: Optional[str] = None
    ):
        """Log state transition to kiosk_events."""
        event = KioskEvent(
            event_id=str(uuid.uuid4()),
            kiosk_id=kiosk_id or "system",
            job_id=job_id,
            event_type="state_transition",
            payload_json={
                "old_state": old_state.value,
                "new_state": new_state.value,
                "error_code": error_code
            },
            message=f"State transition: {old_state.value} -> {new_state.value}"
        )
        self.db.add(event)
        self.db.commit()

