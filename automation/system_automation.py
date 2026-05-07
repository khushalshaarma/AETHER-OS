"""System automation helpers (mouse/keyboard/clipboard/screenshot).

This module acts as a thin wrapper around pyautogui and pyperclip and
provides safe helper functions for common desktop automation tasks.
"""
import logging
from typing import Optional
import pyautogui
import pyperclip
import time

logger = logging.getLogger(__name__)


def click(x: int, y: int) -> bool:
    try:
        pyautogui.click(x, y)
        return True
    except Exception:
        logger.exception("Click failed")
        return False


def type_text(text: str, interval: float = 0.02) -> bool:
    try:
        pyautogui.write(text, interval=interval)
        return True
    except Exception:
        logger.exception("Typing failed")
        return False


def screenshot(path: str) -> bool:
    try:
        img = pyautogui.screenshot()
        img.save(path)
        return True
    except Exception:
        logger.exception("Screenshot failed")
        return False


def clipboard_read() -> str:
    try:
        return pyperclip.paste()
    except Exception:
        logger.exception("Clipboard read failed")
        return ""


def clipboard_write(text: str) -> bool:
    try:
        pyperclip.copy(text)
        return True
    except Exception:
        logger.exception("Clipboard write failed")
        return False
