"""Device monitor for checking printer/scanner status."""
from app.managers.print_manager import print_manager
from app.managers.scan_manager import scan_manager
import shutil
import logging

logger = logging.getLogger(__name__)


class DeviceMonitor:
    """Monitors device status and disk space."""
    
    @staticmethod
    def check_printer_status():
        """Check printer status."""
        return print_manager.check_printer_status()
    
    @staticmethod
    def check_scanner_status():
        """Check scanner status."""
        return scan_manager.check_scanner_status()
    
    @staticmethod
    def get_queue_depth():
        """Get print queue depth."""
        return print_manager.get_queue_depth()
    
    @staticmethod
    def check_disk_space(path: str = "/tmp") -> dict:
        """
        Check available disk space.
        
        Args:
            path: Path to check
            
        Returns:
            Dict with total, used, free in GB
        """
        try:
            stat = shutil.disk_usage(path)
            return {
                "total_gb": stat.total / (1024**3),
                "used_gb": stat.used / (1024**3),
                "free_gb": stat.free / (1024**3),
                "free_percent": (stat.free / stat.total) * 100
            }
        except Exception as e:
            logger.error(f"Failed to check disk space: {e}")
            return {
                "total_gb": 0,
                "used_gb": 0,
                "free_gb": 0,
                "free_percent": 0
            }


# Singleton instance
device_monitor = DeviceMonitor()

