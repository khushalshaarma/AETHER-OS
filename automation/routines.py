"""Automation routines for Jarvis OS.

Routines should be defined as pure functions that the orchestrator can call by name.
"""
from typing import Dict, Any
from utils.logger import get_logger
from actions import app_actions, system_actions

logger = get_logger(__name__)


def study_mode(parameters: Dict[str, Any]) -> Dict[str, Any]:
    """A small routine to simulate setting up a study environment.

    Steps:
        - open browser to a study URL
        - open a notes file
    """
    results = []
    try:
        url = parameters.get("url", "https://www.khanacademy.org")
        r1 = app_actions.open_url({"url": url})
        results.append(r1)

        notes_path = parameters.get("notes_path")
        if notes_path:
            r2 = system_actions.open_file({"path": notes_path})
            results.append(r2)

        logger.info("study_mode executed")
        return {"success": True, "results": results}
    except Exception as e:
        logger.exception("study_mode failed: %s", e)
        return {"success": False, "error": str(e)}


# Routine registry
ROUTINES = {
    "study_mode": study_mode,
}
