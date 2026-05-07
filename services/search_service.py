"""High-level search service using web_scraper and Gemini for summaries."""
from typing import List, Dict, Optional
import logging
from web.web_scraper import search_google, summarize_url
from services.gemini_service import generate_content

logger = logging.getLogger(__name__)


def google_search_and_summarize(query: str, top_n: int = 3) -> List[Dict[str, str]]:
    try:
        results = search_google(query, num=top_n)
        out = []
        for r in results:
            url = r.get("url")
            title = r.get("title")
            summary = summarize_url(url) if url else ""
            # ask Gemini to produce a short summary when available
            if summary:
                ai_summary = generate_content(f"Summarize the following article briefly:\n\n{summary}", timeout=10, retries=1)
                if ai_summary:
                    summary = ai_summary
            out.append({"title": title or "", "url": url or "", "summary": summary or ""})
        return out
    except Exception:
        logger.exception("Search service failed")
        return []
