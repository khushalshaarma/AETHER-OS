"""Simple weather service backed by wttr.in and optional AI formatting."""
import logging
from typing import Optional
from web.web_scraper import get_weather

logger = logging.getLogger(__name__)


def weather_brief(city: str) -> Optional[str]:
    try:
        return get_weather(city)
    except Exception:
        logger.exception("Failed to get weather")
        return None
