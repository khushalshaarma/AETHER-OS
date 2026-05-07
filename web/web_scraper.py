"""Web intelligence and scraping utilities.

Provides high-level functions for fetching pages, extracting text and
summarization helpers. Uses requests + BeautifulSoup and optionally
selenium for dynamic pages.
"""
from typing import Optional, List, Dict
import requests
from bs4 import BeautifulSoup
import logging
import json
import re

logger = logging.getLogger(__name__)


def fetch_url(url: str, timeout: int = 10) -> Optional[str]:
    try:
        headers = {"User-Agent": "Jarvis-Agent/1.0"}
        r = requests.get(url, headers=headers, timeout=timeout)
        r.raise_for_status()
        return r.text
    except Exception as e:
        logger.exception("Failed to fetch url %s: %s", url, e)
        return None


def extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    # remove scripts/styles
    for s in soup(["script", "style", "noscript"]):
        s.decompose()
    text = "\n".join(p.get_text(separator=" ").strip() for p in soup.find_all(["p", "h1", "h2", "h3"]) if p.get_text(strip=True))
    return text.strip()


def summarize_url(url: str, max_chars: int = 2000) -> Optional[str]:
    html = fetch_url(url)
    if not html:
        return None
    text = extract_text(html)
    if not text:
        return None
    # naive summarization: return first N chars up to sentence boundary
    snippet = text[:max_chars]
    # try to cut at last sentence end
    idx = max(snippet.rfind('.'), snippet.rfind('!'), snippet.rfind('?'))
    if idx > 50:
        snippet = snippet[:idx+1]
    return snippet


def search_google(query: str, num: int = 5) -> List[Dict[str, str]]:
    # best-effort using simple Google search via 'https://www.google.com/search?q='
    q = requests.utils.requote_uri(query)
    url = f"https://www.google.com/search?q={q}&num={num}"
    html = fetch_url(url)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    results = []
    for g in soup.select('div.g')[:num]:
        a = g.find('a')
        title = g.find('h3')
        href = a['href'] if a and a.has_attr('href') else None
        if title and href:
            results.append({'title': title.get_text(), 'url': href})
    return results


def get_news() -> List[Dict[str, str]]:
    # try an RSS feed (BBC top stories) as an example
    try:
        r = requests.get('http://feeds.bbci.co.uk/news/rss.xml', timeout=10)
        r.raise_for_status()
        soup = BeautifulSoup(r.content, 'xml')
        items = []
        for it in soup.find_all('item')[:10]:
            items.append({'title': it.title.get_text(), 'link': it.link.get_text()})
        return items
    except Exception:
        logger.exception('Failed to fetch news')
        return []


def get_weather(city: str) -> Optional[str]:
    # naive weather from wttr.in
    try:
        url = f"https://wttr.in/{requests.utils.requote_uri(city)}?format=3"
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        return r.text.strip()
    except Exception:
        logger.exception('Failed to get weather')
        return None
