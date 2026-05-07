"""Camera capture and basic vision utilities using OpenCV."""
import cv2
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def capture_photo(path: str, device: int = 0, timeout: int = 5) -> bool:
    try:
        cap = cv2.VideoCapture(device)
        start = cv2.getTickCount()
        ok = False
        for _ in range(timeout * 5):
            ret, frame = cap.read()
            if ret:
                cv2.imwrite(path, frame)
                ok = True
                break
        cap.release()
        return ok
    except Exception:
        logger.exception("Failed to capture photo")
        return False
