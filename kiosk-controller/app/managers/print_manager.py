"""Print manager handling CUPS integration and mock mode."""
import subprocess
import asyncio
import uuid
from pathlib import Path
from typing import Dict, Optional, Any
from app.config import settings
from app.backend_client.client import backend_client
import logging
import shutil

logger = logging.getLogger(__name__)


class PrintManager:
    """Manages print operations via CUPS or mock mode."""
    
    def __init__(self):
        self.mode = settings.PRINT_MODE
        self.printer_name = settings.PRINTER_NAME
        
        # Setup directories
        if self.mode == "mock":
            self.print_dir = Path(settings.MOCK_PRINT_DIR)
        else:
            self.print_dir = Path(settings.TEMP_PRINT_DIR)
        
        self.print_dir.mkdir(parents=True, exist_ok=True)
        
        # Track active prints
        self.active_prints: Dict[str, Dict[str, Any]] = {}
        
        logger.info(f"PrintManager initialized in {self.mode} mode")
    
    async def start_print(
        self,
        job_id: str,
        pickup_code: str,
        print_token: str,
        document_url: str,
        cups_options: Dict[str, str]
    ) -> str:
        """
        Start printing a job.
        
        Args:
            job_id: Backend job ID
            pickup_code: Pickup code
            print_token: Single-use print token
            document_url: Signed URL to PDF
            cups_options: CUPS print options
            
        Returns:
            Local print ID
        """
        local_print_id = f"lprint_{uuid.uuid4().hex[:8]}"
        
        # Initialize print tracking
        self.active_prints[local_print_id] = {
            "job_id": job_id,
            "pickup_code": pickup_code,
            "status": "QUEUED",
            "progress": 0.0,
            "error_code": None,
            "error_message": None
        }
        
        # Start print in background
        asyncio.create_task(self._execute_print(
            local_print_id,
            job_id,
            document_url,
            cups_options
        ))
        
        logger.info(f"Started print: local_id={local_print_id}, job_id={job_id}")
        
        return local_print_id
    
    async def _execute_print(
        self,
        local_print_id: str,
        job_id: str,
        document_url: str,
        cups_options: Dict[str, str]
    ):
        """
        Execute print operation (background task).
        
        Args:
            local_print_id: Local print ID
            job_id: Backend job ID
            document_url: Signed URL to PDF
            cups_options: CUPS options
        """
        try:
            # Update status
            self.active_prints[local_print_id]["status"] = "DOWNLOADING"
            self.active_prints[local_print_id]["progress"] = 0.1
            
            # Download PDF
            pdf_content = await backend_client.download_document(document_url)
            if not pdf_content:
                raise Exception("Failed to download document")
            
            # Save to temp file
            pdf_path = self.print_dir / f"{job_id}.pdf"
            with open(pdf_path, 'wb') as f:
                f.write(pdf_content)
            
            self.active_prints[local_print_id]["progress"] = 0.3
            
            # Print
            self.active_prints[local_print_id]["status"] = "PRINTING"
            
            if self.mode == "mock":
                await self._mock_print(pdf_path, cups_options)
            else:
                await self._cups_print(pdf_path, cups_options)
            
            # Success
            self.active_prints[local_print_id]["status"] = "COMPLETED"
            self.active_prints[local_print_id]["progress"] = 1.0
            
            # Report to backend
            await backend_client.report_print_result(job_id, "COMPLETED")
            
            # Cleanup
            pdf_path.unlink(missing_ok=True)
            
            logger.info(f"Print completed: {local_print_id}")
            
        except Exception as e:
            logger.error(f"Print failed: {e}")
            
            self.active_prints[local_print_id]["status"] = "FAILED"
            self.active_prints[local_print_id]["error_code"] = "PRINT_ERROR"
            self.active_prints[local_print_id]["error_message"] = str(e)
            
            # Report failure to backend
            await backend_client.report_print_result(
                job_id,
                "FAILED",
                error_code="PRINT_ERROR",
                error_message=str(e)
            )
    
    async def _mock_print(self, pdf_path: Path, cups_options: Dict[str, str]):
        """
        Mock print operation (just copy file).
        
        Args:
            pdf_path: Path to PDF file
            cups_options: CUPS options (ignored)
        """
        # Simulate delay
        await asyncio.sleep(2)
        
        # Copy to printed directory
        dest = self.print_dir / f"printed_{pdf_path.name}"
        shutil.copy(pdf_path, dest)
        
        logger.info(f"[MOCK] Printed to {dest}")
    
    async def _cups_print(self, pdf_path: Path, cups_options: Dict[str, str]):
        """
        Print via CUPS.
        
        Args:
            pdf_path: Path to PDF file
            cups_options: CUPS options
        """
        # Build lp command
        cmd = ["lp", "-d", self.printer_name]
        
        # Add CUPS options
        for key, value in cups_options.items():
            cmd.extend(["-o", f"{key}={value}"])
        
        cmd.append(str(pdf_path))
        
        # Execute print command
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if result.returncode != 0:
                raise Exception(f"CUPS print failed: {result.stderr}")
            
            logger.info(f"CUPS print submitted: {result.stdout}")
            
            # Monitor print job (simplified - just wait)
            await asyncio.sleep(5)
            
        except subprocess.TimeoutExpired:
            raise Exception("Print command timed out")
        except Exception as e:
            raise Exception(f"Print execution failed: {e}")
    
    def get_print_status(self, local_print_id: str) -> Optional[Dict[str, Any]]:
        """
        Get status of a print job.
        
        Args:
            local_print_id: Local print ID
            
        Returns:
            Print status dict or None
        """
        return self.active_prints.get(local_print_id)
    
    def check_printer_status(self) -> Dict[str, Any]:
        """
        Check printer status.
        
        Returns:
            Status dict with status and message
        """
        if self.mode == "mock":
            return {
                "status": "OK",
                "message": "Mock printer ready"
            }
        
        try:
            # Check CUPS status
            result = subprocess.run(
                ["lpstat", "-r"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if "not running" in result.stdout.lower():
                # Try to restart CUPS
                logger.warning("CUPS daemon not running, attempting restart")
                try:
                    subprocess.run(
                        ["systemctl", "restart", "cups"],
                        timeout=10,
                        check=True
                    )
                    return {
                        "status": "OK",
                        "message": "CUPS restarted successfully"
                    }
                except Exception:
                    return {
                        "status": "ERROR",
                        "message": "CUPS daemon not running and restart failed"
                    }
            
            # Check specific printer
            result = subprocess.run(
                ["lpstat", "-p", self.printer_name],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                return {
                    "status": "OFFLINE",
                    "message": f"Printer {self.printer_name} not found"
                }
            
            if "disabled" in result.stdout.lower():
                return {
                    "status": "OFFLINE",
                    "message": "Printer is disabled"
                }
            
            return {
                "status": "OK",
                "message": "Printer ready"
            }
            
        except subprocess.TimeoutExpired:
            return {
                "status": "ERROR",
                "message": "Printer status check timed out"
            }
        except Exception as e:
            logger.error(f"Failed to check printer status: {e}")
            return {
                "status": "ERROR",
                "message": str(e)
            }
    
    def get_queue_depth(self) -> int:
        """
        Get number of jobs in print queue.
        
        Returns:
            Queue depth
        """
        if self.mode == "mock":
            return len([p for p in self.active_prints.values() if p["status"] in ["QUEUED", "PRINTING"]])
        
        try:
            result = subprocess.run(
                ["lpstat", "-W", "not-completed"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            # Count lines (each line is a job)
            jobs = [line for line in result.stdout.split('\n') if line.strip()]
            return len(jobs)
            
        except Exception as e:
            logger.error(f"Failed to get queue depth: {e}")
            return 0


# Singleton instance
print_manager = PrintManager()

