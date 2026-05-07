"""OCR service wrapper around pytesseract and OpenCV."""
import pytesseract
import cv2
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def ocr_image(path: str) -> str:
    try:
        img = cv2.imread(path)
        if img is None:
            return ""
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        text = pytesseract.image_to_string(gray)
        return text
    except Exception:
        logger.exception("OCR failed")
        return ""
