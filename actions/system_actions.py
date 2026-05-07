"""System-level actions such as adjusting volume or opening system utilities.

Keep these OS-aware and small so they can be replaced per target OS.
"""
from typing import Dict, Any
import platform
import subprocess
from utils.logger import get_logger
import os

logger = get_logger(__name__)


def noop_action(parameters: Dict[str, Any]) -> Dict[str, Any]:
    """A no-op action used as a safe default."""
    logger.debug("noop_action called")
    return {"success": True, "message": "No operation performed"}


def open_file(parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Open a file with the default application.

    Expected parameters: {"path": "/path/to/file"}
    """
    path = parameters.get("path")
    if not path:
        logger.error("open_file missing 'path' parameter")
        return {"success": False, "message": "Missing path parameter"}

    try:
        system = platform.system()
        if system == "Windows":
            subprocess.Popen(["start", "", path], shell=True)
        elif system == "Darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])

        logger.info("Opened file: %s", path)
        return {"success": True, "message": f"Opened {path}"}
    except Exception as e:
        logger.exception("Failed to open file: %s", e)
        return {"success": False, "message": str(e)}


def shutdown(parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Shutdown the system immediately (Windows behavior)."""
    try:
        if os.name == "nt":
            os.system("shutdown /s /t 1")
        elif platform.system() == "Darwin":
            os.system("sudo shutdown -h now")
        else:
            os.system("shutdown -h now")
        logger.info("Shutdown initiated")
        return {"success": True, "message": "Shutdown initiated"}
    except Exception as e:
        logger.exception("Failed to shutdown: %s", e)
        return {"success": False, "message": str(e)}


def sleep(parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Put the system to sleep/suspend."""
    try:
        if os.name == "nt":
            # Windows: use rundll32 powrprof
            os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
        elif platform.system() == "Darwin":
            os.system("pmset sleepnow")
        else:
            # Linux: try systemctl suspend
            os.system("systemctl suspend")
        logger.info("Sleep initiated")
        return {"success": True, "message": "Sleep initiated"}
    except Exception as e:
        logger.exception("Failed to sleep: %s", e)
        return {"success": False, "message": str(e)}
