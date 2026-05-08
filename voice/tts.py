
"""TTS using edge-tts.

This module provides an async `speak` function that synthesizes text using
Microsoft Edge TTS voices and plays back the generated audio. It uses the
edge-tts package which does not require OS-specific engines.
"""
from __future__ import annotations

import asyncio
import tempfile
import os
import sys
from pathlib import Path
from utils.logger import get_logger

logger = get_logger(__name__)

try:
    import edge_tts
    _HAS_EDGE_TTS = True
except Exception:
    edge_tts = None  # type: ignore
    _HAS_EDGE_TTS = False

try:
    import pygame
    _HAS_PYGAME = True
except Exception:
    pygame = None  # type: ignore
    _HAS_PYGAME = False


class TextToSpeech:
    def __init__(self, voice: str = "en-IN-PrabhatNeural") -> None:
        self.voice = voice
        if not _HAS_EDGE_TTS:
            logger.warning("edge-tts not available; TTS will fallback to print-only")

    async def _speak_async(self, text: str) -> None:
        # create a temporary file name and write the mp3
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
            filename = f.name

        try:
            communicate = edge_tts.Communicate(text, self.voice)
            await communicate.save(filename)

            # Prefer pygame for deterministic playback behavior
            if _HAS_PYGAME:
                try:
                    pygame.mixer.init()
                    pygame.mixer.music.load(filename)
                    pygame.mixer.music.play()
                    # wait until playback finishes
                    while pygame.mixer.music.get_busy():
                        await asyncio.sleep(0.05)
                    return
                except Exception:
                    logger.exception("pygame playback failed; falling back to system player")

            # Fallback to platform default player if pygame isn't available
            if sys.platform.startswith("win"):
                try:
                    os.startfile(filename)
                except Exception:
                    os.system(f'start "" "{filename}"')
            elif sys.platform == "darwin":
                os.system(f'open "{filename}"')
            else:
                os.system(f'xdg-open "{filename}"')

        except Exception as e:
            logger.exception("edge-tts synthesis failed: %s", e)

    def speak(self, text: str, wait: bool = True) -> None:
        # Print the response as well for visibility
        print(f"Jarvis: {text}")

        if not _HAS_EDGE_TTS:
            # fallback: only print
            logger.info("TTS fallback (print): %s", text)
            return

        if wait:
            try:
                asyncio.run(self._speak_async(text))
            except Exception:
                logger.exception("Synchronous TTS playback failed")
        else:
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    asyncio.create_task(self._speak_async(text))
                else:
                    loop.run_until_complete(self._speak_async(text))
            except RuntimeError:
                try:
                    asyncio.run(self._speak_async(text))
                except Exception:
                    logger.exception("Async fallback TTS playback failed")


def speak(text: str, wait: bool = True) -> None:
    tts = TextToSpeech()
    tts.speak(text, wait=wait)
