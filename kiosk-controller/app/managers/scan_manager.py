"""Scan manager handling SANE integration and mock mode."""
import subprocess
import asyncio
import uuid
from pathlib import Path
from typing import Dict, Optional, Any, List
from app.config import settings
from app.backend_client.client import backend_client
import logging
import shutil
import httpx
from pypdf import PdfMerger
import img2pdf

logger = logging.getLogger(__name__)


class ScanManager:
    """Manages scan operations via SANE or mock mode."""
    
    def __init__(self):
        self.mode = settings.SCAN_MODE
        self.scanner_device = settings.SCANNER_DEVICE
        
        # Setup directories
        if self.mode == "mock":
            self.scan_dir = Path(settings.MOCK_SCAN_DIR)
        else:
            self.scan_dir = Path(settings.TEMP_SCAN_DIR)
        
        self.scan_dir.mkdir(parents=True, exist_ok=True)
        
        # Track active scans
        self.active_scans: Dict[str, Dict[str, Any]] = {}
        
        logger.info(f"ScanManager initialized in {self.mode} mode")
    
    async def count_pages(
        self,
        source: str = "ADF",
        max_pages: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Pre-scan to count pages in ADF (anti-fraud measure).
        
        Args:
            source: Scan source (ADF)
            max_pages: Maximum pages to scan
            
        Returns:
            Dict with page_count and sample_previews
        """
        if self.mode == "mock":
            # Mock: return random count
            import random
            count = random.randint(1, 10)
            return {
                "page_count": count,
                "sample_previews": [],
                "warnings": []
            }
        
        try:
            # Run scanimage in test mode to count pages
            # This is a simplified version - in production you'd do actual ADF counting
            result = subprocess.run(
                ["scanimage", "-L"],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode != 0:
                raise Exception("Scanner not available")
            
            # For MVP, return estimated count
            return {
                "page_count": 0,
                "sample_previews": [],
                "warnings": ["Page count estimation not implemented"]
            }
            
        except Exception as e:
            logger.error(f"Page count failed: {e}")
            raise
    
    async def start_scan(
        self,
        mode: str,
        session_id: str,
        phone_number: Optional[str] = None,
        max_pages: Optional[int] = None
    ) -> str:
        """
        Start scan operation.
        
        Args:
            mode: SCAN_TO_WHATSAPP or COPY
            session_id: Unique scan session ID
            phone_number: Phone number (for SCAN_TO_WHATSAPP mode)
            max_pages: Maximum pages to scan
            
        Returns:
            Local scan ID
        """
        local_scan_id = f"lscan_{uuid.uuid4().hex[:8]}"
        
        # Initialize scan tracking
        self.active_scans[local_scan_id] = {
            "session_id": session_id,
            "mode": mode,
            "phone_number": phone_number,
            "status": "STARTED",
            "page_count": 0,
            "error_code": None,
            "error_message": None
        }
        
        # Start scan in background
        asyncio.create_task(self._execute_scan(
            local_scan_id,
            mode,
            session_id,
            phone_number,
            max_pages
        ))
        
        logger.info(f"Started scan: local_id={local_scan_id}, mode={mode}")
        
        return local_scan_id
    
    async def _execute_scan(
        self,
        local_scan_id: str,
        mode: str,
        session_id: str,
        phone_number: Optional[str],
        max_pages: Optional[int]
    ):
        """
        Execute scan operation (background task).
        
        Args:
            local_scan_id: Local scan ID
            mode: SCAN_TO_WHATSAPP or COPY
            session_id: Scan session ID
            phone_number: Phone number
            max_pages: Max pages
        """
        try:
            # Update status
            self.active_scans[local_scan_id]["status"] = "SCANNING"
            
            # Scan pages
            if self.mode == "mock":
                pdf_path = await self._mock_scan(session_id)
                page_count = 5  # Mock page count
            else:
                pdf_path = await self._sane_scan(session_id, max_pages)
                page_count = await self._count_pdf_pages(pdf_path)
            
            self.active_scans[local_scan_id]["page_count"] = page_count
            
            if mode == "SCAN_TO_WHATSAPP":
                # Upload and deliver via WhatsApp
                self.active_scans[local_scan_id]["status"] = "UPLOADING"
                
                # Get upload URL
                init_response = await backend_client.scan_upload_init(
                    session_id, phone_number
                )
                
                if not init_response:
                    raise Exception("Failed to initialize upload")
                
                upload_url = init_response["upload_url"]
                
                # Upload PDF
                with open(pdf_path, 'rb') as f:
                    pdf_content = f.read()
                
                async with httpx.AsyncClient(timeout=60.0) as client:
                    response = await client.put(upload_url, content=pdf_content)
                    response.raise_for_status()
                
                # Finalize scan
                object_key = f"scans/{session_id}.pdf"
                finalize_response = await backend_client.scan_finalize(
                    session_id, object_key, page_count
                )
                
                if not finalize_response:
                    raise Exception("Failed to finalize scan")
                
                self.active_scans[local_scan_id]["status"] = "DELIVERED"
                
            elif mode == "COPY":
                # Print directly
                self.active_scans[local_scan_id]["status"] = "PRINTING"
                
                # Import print manager (avoid circular import)
                from app.managers.print_manager import print_manager
                
                # Create mock print job
                # In production, you'd integrate properly with print manager
                await asyncio.sleep(3)  # Simulate printing
                
                self.active_scans[local_scan_id]["status"] = "COMPLETED"
            
            # Cleanup
            pdf_path.unlink(missing_ok=True)
            
            logger.info(f"Scan completed: {local_scan_id}")
            
        except Exception as e:
            logger.error(f"Scan failed: {e}")
            
            self.active_scans[local_scan_id]["status"] = "FAILED"
            self.active_scans[local_scan_id]["error_code"] = "SCAN_ERROR"
            self.active_scans[local_scan_id]["error_message"] = str(e)
    
    async def _mock_scan(self, session_id: str) -> Path:
        """
        Mock scan operation (use sample PDF).
        
        Args:
            session_id: Scan session ID
            
        Returns:
            Path to scanned PDF
        """
        # Simulate delay
        await asyncio.sleep(3)
        
        # Create a simple mock PDF
        output_path = self.scan_dir / f"{session_id}.pdf"
        
        # In mock mode, just create a placeholder file
        # In real implementation, you'd have a sample PDF
        output_path.write_text("Mock scan PDF content")
        
        logger.info(f"[MOCK] Scanned to {output_path}")
        
        return output_path
    
    async def _sane_scan(
        self,
        session_id: str,
        max_pages: Optional[int]
    ) -> Path:
        """
        Scan via SANE (ADF batch).
        
        Args:
            session_id: Scan session ID
            max_pages: Maximum pages
            
        Returns:
            Path to merged PDF
        """
        scan_batch_dir = self.scan_dir / f"batch_{session_id}"
        scan_batch_dir.mkdir(exist_ok=True)
        
        try:
            # Scan batch from ADF
            cmd = [
                "scanimage",
                "--device", self.scanner_device,
                "--source", "ADF",
                "--format", "tiff",
                "--batch", str(scan_batch_dir / "page_%04d.tiff")
            ]
            
            if max_pages:
                cmd.extend(["--batch-count", str(max_pages)])
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minutes max
            )
            
            if result.returncode != 0:
                raise Exception(f"SANE scan failed: {result.stderr}")
            
            # Merge TIFFs to PDF
            tiff_files = sorted(scan_batch_dir.glob("page_*.tiff"))
            
            if not tiff_files:
                raise Exception("No pages scanned")
            
            # Convert to PDF using img2pdf
            output_path = self.scan_dir / f"{session_id}.pdf"
            
            with open(output_path, 'wb') as f:
                f.write(img2pdf.convert([str(p) for p in tiff_files]))
            
            # Cleanup TIFF files
            shutil.rmtree(scan_batch_dir)
            
            logger.info(f"SANE scan completed: {len(tiff_files)} pages")
            
            return output_path
            
        except subprocess.TimeoutExpired:
            shutil.rmtree(scan_batch_dir, ignore_errors=True)
            raise Exception("Scan timed out")
        except Exception as e:
            shutil.rmtree(scan_batch_dir, ignore_errors=True)
            raise Exception(f"Scan failed: {e}")
    
    async def _count_pdf_pages(self, pdf_path: Path) -> int:
        """
        Count pages in PDF.
        
        Args:
            pdf_path: Path to PDF
            
        Returns:
            Page count
        """
        try:
            from pypdf import PdfReader
            with open(pdf_path, 'rb') as f:
                reader = PdfReader(f)
                return len(reader.pages)
        except Exception as e:
            logger.error(f"Failed to count PDF pages: {e}")
            return 0
    
    def get_scan_status(self, local_scan_id: str) -> Optional[Dict[str, Any]]:
        """
        Get status of a scan job.
        
        Args:
            local_scan_id: Local scan ID
            
        Returns:
            Scan status dict or None
        """
        return self.active_scans.get(local_scan_id)
    
    def check_scanner_status(self) -> Dict[str, Any]:
        """
        Check scanner status.
        
        Returns:
            Status dict with status and message
        """
        if self.mode == "mock":
            return {
                "status": "OK",
                "message": "Mock scanner ready"
            }
        
        try:
            # Check SANE
            result = subprocess.run(
                ["scanimage", "-L"],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode != 0:
                return {
                    "status": "ERROR",
                    "message": "SANE not available"
                }
            
            if not result.stdout.strip():
                return {
                    "status": "OFFLINE",
                    "message": "No scanners found"
                }
            
            return {
                "status": "OK",
                "message": "Scanner ready"
            }
            
        except subprocess.TimeoutExpired:
            return {
                "status": "ERROR",
                "message": "Scanner status check timed out"
            }
        except Exception as e:
            logger.error(f"Failed to check scanner status: {e}")
            return {
                "status": "ERROR",
                "message": str(e)
            }


# Singleton instance
scan_manager = ScanManager()

