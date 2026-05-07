"""Security wrapper that prompts for confirmation before dangerous ops."""
from typing import Callable
import logging

logger = logging.getLogger(__name__)


def confirm(prompt: str, default: bool = False) -> bool:
    try:
        # simple CLI confirm; future: GUI confirm
        resp = input(f"{prompt} (y/N): ")
        return resp.strip().lower().startswith('y')
    except Exception:
        logger.exception("Confirmation failed; defaulting to no")
        return default


def require_confirmation(action: Callable, prompt: str, *args, **kwargs):
    if confirm(prompt):
        try:
            return action(*args, **kwargs)
        except Exception:
            logger.exception("Action failed after confirmation")
            return None
    else:
        logger.info("User cancelled action: %s", prompt)
        return None
