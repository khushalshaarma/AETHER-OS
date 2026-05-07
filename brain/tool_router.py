"""Tool router to decide which subsystem should handle a query.

This module provides a simple classifier that maps user text into
action categories like web_search, desktop_action, system_action, etc.
It is intentionally lightweight; a future version could use an LLM
to make routing decisions.
"""
from typing import Dict
import logging
from utils.fuzzy import best_match

logger = logging.getLogger(__name__)

ROUTES = [
    ("web_search", ["search", "google", "look up", "find"]),
    ("browser_action", ["youtube", "play", "open website", "open youtube"]),
    ("desktop_action", ["open", "launch", "start", "close", "kill"]),
    ("system_action", ["shutdown", "restart", "sleep", "lock"]),
    ("media_control", ["pause", "play", "next song", "previous song", "volume"]),
    ("productivity_action", ["remind", "reminder", "timer", "note", "create folder", "search file"]),
    ("memory_lookup", ["remember", "what do i", "do i have", "recall"]),
]


def route(text: str) -> Dict[str, str]:
    t = (text or "").lower()
    # check phrases for direct mapping
    for route_name, keys in ROUTES:
        for k in keys:
            if k in t:
                logger.debug("Tool router matched %s for key %s", route_name, k)
                return {"route": route_name}

    # fallback to fuzzy match against route keywords
    all_keys = {k for _, keys in ROUTES for k in keys}
    fm = best_match(t, all_keys, threshold=0.6)
    if fm:
        # find route containing the matched key
        for route_name, keys in ROUTES:
            if fm[0] in keys:
                return {"route": route_name}

    # default to conversation
    return {"route": "ai_conversation"}
