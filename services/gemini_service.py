"""Gemini (Google Generative Language) REST client service.

Provides a simple wrapper that posts the exact payload shape required and
returns assistant text, with retries and defensive parsing.
"""
from typing import Optional
import requests
import logging
import config

logger = logging.getLogger(__name__)


def generate_content(prompt: str, timeout: int = 20, retries: int = 2) -> Optional[str]:
    url = f"{config.GEMINI_BASE_URL}/models/{config.GEMINI_MODEL}:generateContent?key={config.GEMINI_API_KEY}"
    body = {"contents": [{"parts": [{"text": prompt}] }]}

    for attempt in range(retries + 1):
        try:
            resp = requests.post(url, json=body, headers={"Content-Type": "application/json"}, timeout=timeout)
        except Exception as e:
            logger.exception("Network error calling Gemini: %s", e)
            if attempt >= retries:
                return None
            continue

        if resp.status_code < 200 or resp.status_code >= 300:
            logger.error("Gemini HTTP error %d", resp.status_code)
            logger.error("Gemini response body: %s", resp.text)
            if attempt >= retries:
                return None
            continue

        try:
            data = resp.json()
        except Exception:
            logger.exception("Failed to decode Gemini JSON")
            logger.error("Raw Gemini response: %s", resp.text)
            return None

        try:
            cands = data.get("candidates")
            if not cands or not isinstance(cands, list):
                logger.error("No candidates in Gemini response: %s", data)
                return None
            first = cands[0]
            content = first.get("content")
            parts = content.get("parts")
            text = parts[0].get("text")
            if isinstance(text, str):
                return text.strip()
        except Exception:
            logger.exception("Unexpected Gemini response shape: %s", data)
            logger.error("Raw Gemini response: %s", resp.text)
            return None

    return None
