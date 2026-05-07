"""News aggregation service."""
from typing import List, Dict
import logging
from web.web_scraper import get_news

logger = logging.getLogger(__name__)


def top_headlines(limit: int = 5) -> List[Dict[str, str]]:
    try:
        items = get_news()
        return items[:limit]
    except Exception:
        logger.exception("Failed to fetch headlines")
        return []
