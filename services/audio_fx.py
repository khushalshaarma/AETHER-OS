"""Simple audio effects service with safe fallbacks.

This module provides play_* functions used by the UI for startup/wake/
processing/success/error sounds. If optional audio libraries are missing,
functions become no-ops.
"""
from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

# Try to import a lightweight playback library
_has_simpleaudio = False
try:
    import simpleaudio as sa  # type: ignore
    _has_simpleaudio = True
except Exception:
    _has_simpleaudio = False


def _play_wav(path: str) -> None:
    try:
        if not os.path.exists(path):
            logger.debug("Audio file not found: %s", path)
            return
        if _has_simpleaudio:
            wave_obj = sa.WaveObject.from_wave_file(path)
            play_obj = wave_obj.play()
            # don't block; let audio play asynchronously
        else:
            logger.debug("simpleaudio missing; cannot play %s", path)
    except Exception:
        logger.exception("Failed to play audio: %s", path)


def play_startup() -> None:
    _play_wav(os.path.join(os.path.dirname(__file__), '..', 'ui', 'assets', 'sounds', 'startup.wav'))


def play_wake() -> None:
    _play_wav(os.path.join(os.path.dirname(__file__), '..', 'ui', 'assets', 'sounds', 'wake.wav'))


def play_processing() -> None:
    _play_wav(os.path.join(os.path.dirname(__file__), '..', 'ui', 'assets', 'sounds', 'processing.wav'))


def play_success() -> None:
    _play_wav(os.path.join(os.path.dirname(__file__), '..', 'ui', 'assets', 'sounds', 'success.wav'))


def play_error() -> None:
    _play_wav(os.path.join(os.path.dirname(__file__), '..', 'ui', 'assets', 'sounds', 'error.wav'))
