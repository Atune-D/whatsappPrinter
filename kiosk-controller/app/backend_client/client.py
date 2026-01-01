"""Backend API client for kiosk controller."""
import httpx
from typing import Dict, Any, Optional
from app.config import settings
import logging
import time
import json
from pathlib import Path

logger = logging.getLogger(__name__)


class BackendClient:
    """HTTP client for communicating with cloud backend."""
    
    def __init__(self):
        self.base_url = settings.BACKEND_URL
        self.kiosk_id = settings.KIOSK_ID
        self.token = settings.KIOSK_TOKEN
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }
        self.pending_results_file = Path("/tmp/pending_print_results.json")
        self._load_pending_results()
    
    def _load_pending_results(self):
        """Load pending results from disk."""
        self.pending_results = []
        if self.pending_results_file.exists():
            try:
                with open(self.pending_results_file, 'r') as f:
                    self.pending_results = json.load(f)
            except Exception as e:
                logger.error(f"Failed to load pending results: {e}")
    
    def _save_pending_results(self):
        """Save pending results to disk."""
        try:
            with open(self.pending_results_file, 'w') as f:
                json.dump(self.pending_results, f)
        except Exception as e:
            logger.error(f"Failed to save pending results: {e}")
    
    async def _request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict[str, Any]] = None,
        max_retries: int = None
    ) -> Optional[Dict[str, Any]]:
        """
        Make HTTP request with exponential backoff retry.
        
        Args:
            method: HTTP method
            endpoint: API endpoint
            data: Request body
            max_retries: Maximum retry attempts
            
        Returns:
            Response data or None if failed
        """
        max_retries = max_retries or settings.MAX_RETRY_ATTEMPTS
        url = f"{self.base_url}{endpoint}"
        
        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    if method == "GET":
                        response = await client.get(url, headers=self.headers)
                    elif method == "POST":
                        response = await client.post(url, headers=self.headers, json=data)
                    elif method == "PUT":
                        response = await client.put(url, headers=self.headers, json=data)
                    else:
                        raise ValueError(f"Unsupported method: {method}")
                    
                    response.raise_for_status()
                    return response.json()
                    
            except httpx.HTTPError as e:
                logger.error(f"Request failed (attempt {attempt + 1}/{max_retries}): {e}")
                
                if attempt < max_retries - 1:
                    # Exponential backoff
                    delay = settings.RETRY_BASE_DELAY_SECONDS * (2 ** attempt)
                    logger.info(f"Retrying in {delay} seconds...")
                    time.sleep(delay)
                else:
                    logger.error(f"All retry attempts exhausted for {endpoint}")
                    return None
    
    async def lookup_job(self, pickup_code: str) -> Optional[Dict[str, Any]]:
        """
        Lookup job by pickup code.
        
        Args:
            pickup_code: 6-digit pickup code
            
        Returns:
            Job metadata or None
        """
        response = await self._request(
            "POST",
            "/api/kiosk/jobs/lookup",
            data={"pickup_code": pickup_code}
        )
        return response
    
    async def confirm_print(
        self,
        job_id: str,
        pickup_code: str
    ) -> Optional[Dict[str, Any]]:
        """
        Confirm print after user confirmation.
        
        Args:
            job_id: Job ID
            pickup_code: Pickup code
            
        Returns:
            Print token and document URL or None
        """
        response = await self._request(
            "POST",
            f"/api/kiosk/jobs/{job_id}/confirm-print",
            data={"pickup_code": pickup_code}
        )
        return response
    
    async def download_document(self, document_url: str) -> Optional[bytes]:
        """
        Download document PDF.
        
        Args:
            document_url: Signed URL to document
            
        Returns:
            PDF content or None
        """
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.get(document_url)
                response.raise_for_status()
                return response.content
        except Exception as e:
            logger.error(f"Failed to download document: {e}")
            return None
    
    async def report_print_result(
        self,
        job_id: str,
        status: str,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None
    ) -> bool:
        """
        Report print result to backend.
        
        Args:
            job_id: Job ID
            status: COMPLETED or FAILED
            error_code: Optional error code
            error_message: Optional error message
            
        Returns:
            True if reported successfully
        """
        data = {"status": status}
        if error_code:
            data["error_code"] = error_code
        if error_message:
            data["error_message"] = error_message
        
        response = await self._request(
            "POST",
            f"/api/kiosk/jobs/{job_id}/print-result",
            data=data
        )
        
        if response is None:
            # Add to pending queue
            self.pending_results.append({
                "job_id": job_id,
                "data": data,
                "timestamp": time.time()
            })
            self._save_pending_results()
            logger.warning(f"Added print result to pending queue: {job_id}")
            return False
        
        return True
    
    async def retry_pending_results(self) -> int:
        """
        Retry all pending print results.
        
        Returns:
            Number of successfully sent results
        """
        if not self.pending_results:
            return 0
        
        sent_count = 0
        remaining = []
        
        for item in self.pending_results:
            job_id = item["job_id"]
            data = item["data"]
            
            response = await self._request(
                "POST",
                f"/api/kiosk/jobs/{job_id}/print-result",
                data=data,
                max_retries=1  # Single attempt for retries
            )
            
            if response is not None:
                sent_count += 1
                logger.info(f"Successfully sent pending result for job {job_id}")
            else:
                remaining.append(item)
        
        self.pending_results = remaining
        self._save_pending_results()
        
        return sent_count
    
    async def scan_upload_init(
        self,
        session_id: str,
        phone_number: str
    ) -> Optional[Dict[str, Any]]:
        """
        Initialize scan upload.
        
        Args:
            session_id: Scan session ID
            phone_number: Phone number to send scan to
            
        Returns:
            Upload URL or None
        """
        response = await self._request(
            "POST",
            "/api/kiosk/scan/upload-init",
            data={
                "session_id": session_id,
                "phone_number": phone_number
            }
        )
        return response
    
    async def scan_finalize(
        self,
        session_id: str,
        object_key: str,
        page_count: int
    ) -> Optional[Dict[str, Any]]:
        """
        Finalize scan and trigger WhatsApp delivery.
        
        Args:
            session_id: Scan session ID
            object_key: S3 object key
            page_count: Number of pages
            
        Returns:
            Delivery status or None
        """
        response = await self._request(
            "POST",
            "/api/kiosk/scan/finalize",
            data={
                "session_id": session_id,
                "object_key": object_key,
                "page_count": page_count
            }
        )
        return response
    
    async def send_heartbeat(
        self,
        printer_status: Dict[str, Any],
        scanner_status: Dict[str, Any],
        queue_depth: int
    ) -> bool:
        """
        Send heartbeat with device status.
        
        Args:
            printer_status: Printer status dict
            scanner_status: Scanner status dict
            queue_depth: Print queue depth
            
        Returns:
            True if sent successfully
        """
        from datetime import datetime
        
        data = {
            "kiosk_id": self.kiosk_id,
            "timestamp": datetime.utcnow().isoformat(),
            "printer": printer_status,
            "scanner": scanner_status,
            "queue_depth": queue_depth,
            "paper_level": "unknown",
            "ink_level": "unknown"
        }
        
        response = await self._request(
            "POST",
            "/api/kiosk/heartbeat",
            data=data,
            max_retries=1  # Don't retry heartbeats too much
        )
        
        return response is not None


# Singleton instance
backend_client = BackendClient()

