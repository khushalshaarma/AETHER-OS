"""Fuzzy matching utilities.

Prefer rapidfuzz for performance; fall back to difflib when unavailable.
"""
from typing import Iterable, Optional, Tuple

try:
    from rapidfuzz import fuzz
    _HAS_RAPIDFUZZ = True
except Exception:
    import difflib
    _HAS_RAPIDFUZZ = False


def best_match(query: str, choices: Iterable[str], threshold: float = 0.6) -> Optional[Tuple[str, float]]:
    """Return (best_choice, score) where score is 0..1, or None if no good match.

    Uses rapidfuzz (higher perf) when available, otherwise difflib.SequenceMatcher.
    """
    q = (query or "").lower()
    best = None
    best_score = 0.0

    for c in choices:
        if not c:
            continue
        cand = c.lower()
        if _HAS_RAPIDFUZZ:
            try:
                score = fuzz.ratio(q, cand) / 100.0
            except Exception:
                score = 0.0
        else:
            score = difflib.SequenceMatcher(None, q, cand).ratio()

        if score > best_score:
            best_score = score
            best = c

    if best_score >= threshold:
        return best, best_score
    return None
