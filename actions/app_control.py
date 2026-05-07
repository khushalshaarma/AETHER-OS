"""Application control actions.

Open/close applications, detect running apps, and perform safe process
termination. Uses os, subprocess and psutil.
"""
from typing import Dict, Any
import os
import subprocess
import shlex
import logging

logger = logging.getLogger(__name__)

# psutil is optional; if missing, provide graceful degraded behavior
try:
    import psutil  # type: ignore
except Exception:
    psutil = None
    logger.debug("psutil not available; process-related actions will be limited")


def open_app(parameters: Dict[str, Any]) -> Dict[str, Any]:
    app = parameters.get("app") or parameters.get("command")
    if not app:
        return {"success": False, "message": "Missing app parameter"}

    try:
        a = app.lower()
        if "chrome" in a:
            if os.name == "nt":
                os.system("start chrome")
            else:
                subprocess.Popen(["google-chrome"])
            return {"success": True, "message": "Launched Chrome"}

        if "vscode" in a or "code" == a:
            subprocess.Popen(["code"])
            return {"success": True, "message": "Launched VSCode"}

        if "spotify" in a:
            subprocess.Popen(["spotify"])
            return {"success": True, "message": "Launched Spotify"}

        # generic shell command
        cmd = parameters.get("command")
        if cmd:
            args = shlex.split(cmd)
            subprocess.Popen(args)
            return {"success": True, "message": f"Launched {cmd}"}

        return {"success": False, "message": f"Unknown app {app}"}
    except Exception as e:
        logger.exception("Failed to open app: %s", e)
        return {"success": False, "message": str(e)}


def list_running_apps() -> Dict[str, Any]:
    if not psutil:
        return {"success": False, "message": "psutil not installed", "processes": []}

    procs = []
    for p in psutil.process_iter(["pid", "name", "exe"]):
        try:
            procs.append({"pid": p.info["pid"], "name": p.info.get("name"), "exe": p.info.get("exe")})
        except Exception:
            continue
    return {"success": True, "processes": procs}


def kill_process(parameters: Dict[str, Any]) -> Dict[str, Any]:
    pid = parameters.get("pid")
    name = parameters.get("name")
    try:
        if not psutil:
            logger.error("psutil required to kill processes but is not installed")
            return {"success": False, "message": "psutil not installed"}
        if pid:
            p = psutil.Process(int(pid))
            p.terminate()
            return {"success": True, "message": f"Terminated pid {pid}"}
        if name:
            killed = 0
            for p in psutil.process_iter(["name"]):
                if p.info.get("name") and name.lower() in p.info.get("name").lower():
                    try:
                        p.terminate(); killed += 1
                    except Exception:
                        continue
            return {"success": True, "message": f"Terminated {killed} processes named {name}"}
        return {"success": False, "message": "pid or name required"}
    except Exception as e:
        logger.exception("Failed to kill process: %s", e)
        return {"success": False, "message": str(e)}
