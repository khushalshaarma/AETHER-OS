"""Application-level actions (open apps, open URLs, etc.).

These actions should be simple wrappers that can be expanded per-platform.
"""
from typing import Dict, Any
import webbrowser
import subprocess
import shlex
import os
import sys
from utils.logger import get_logger

logger = get_logger(__name__)


def open_url(parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Open a URL in the default browser.

    Expected parameters: {"url": "https://..."}
    """
    url = parameters.get("url")
    if not url:
        logger.error("open_url missing 'url' parameter")
        return {"success": False, "message": "Missing url parameter"}

    try:
        webbrowser.open(url)
        logger.info("Opened URL: %s", url)
        return {"success": True, "message": f"Opened {url}"}
    except Exception as e:
        logger.exception("Failed to open URL: %s", e)
        return {"success": False, "message": str(e)}


def launch_app(parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Launch an application by command.

    Expected parameters: {"command": "path_or_command"}
    """
    # Support high-level app names for convenience
    app = parameters.get("app") or parameters.get("command")
    if not app:
        logger.error("launch_app missing 'app' or 'command' parameter")
        return {"success": False, "message": "Missing app/command parameter"}

    try:
        a = app.lower()
        if "chrome" in a:
            # Windows: start chrome
            if os.name == "nt":
                os.system("start chrome")
            else:
                subprocess.Popen(["google-chrome", a])
            logger.info("Launched Chrome")
            return {"success": True, "message": "Launched chrome"}

        if "file_manager" in a or "file manager" in a or "explorer" in a:
            if os.name == "nt":
                os.system("explorer")
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "/System/Applications/Finder.app"])  # best-effort
            else:
                subprocess.Popen(["xdg-open", "/"])  # open root
            logger.info("Opened file manager")
            return {"success": True, "message": "Opened file manager"}

        if "notepad" in a:
            if os.name == "nt":
                os.system("notepad")
            else:
                subprocess.Popen(["gedit"])  # fallback on Unix
            logger.info("Opened notepad")
            return {"success": True, "message": "Opened notepad"}

        # if command provided as raw shell string
        cmd = parameters.get("command")
        if cmd:
            args = shlex.split(cmd)
            subprocess.Popen(args)
            logger.info("Launched app with command: %s", cmd)
            return {"success": True, "message": f"Launched {cmd}"}

        logger.error("Unknown app command: %s", app)
        return {"success": False, "message": f"Unknown app {app}"}
    except Exception as e:
        logger.exception("Failed to launch app: %s", e)
        return {"success": False, "message": str(e)}
