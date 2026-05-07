
"""STT using sounddevice + faster-whisper.

This replaces the SpeechRecognition/pyaudio approach with direct audio
recording via sounddevice and transcription using faster-whisper. The
implementation records a short clip, saves to WAV, and transcribes with
the tiny/small model for speed.

Behavior:
 - listen() records (default 8s) or until silence detection (simple RMS-based)
 - returns lowercase text or None
 - falls back to keyboard input when recording/transcription fails
"""
from __future__ import annotations

import tempfile
import time
import os
import sys
from typing import Optional, Callable
from pathlib import Path
from utils.logger import get_logger

logger = get_logger(__name__)

# We'll attempt to import the optional runtime dependencies and set flags.
try:
    import sounddevice as sd
    from scipy.io.wavfile import write as wav_write
    _HAS_SOUNDDEVICE = True
except Exception:
    sd = None  # type: ignore
    wav_write = None  # type: ignore
    _HAS_SOUNDDEVICE = False

try:
    # faster-whisper API
    from faster_whisper import WhisperModel

    _HAS_FASTER_WHISPER = True
except Exception:
    WhisperModel = None  # type: ignore
    _HAS_FASTER_WHISPER = False


class SpeechToText:
    """Record audio with sounddevice and transcribe with faster-whisper.

    The class is intentionally lightweight — it selects a small model for
    decent latency. Callers should treat this as potentially blocking;
    consider running `listen()` on a worker thread if you need UI responsiveness.
    """

    def __init__(self, model_size: str = "base", duration: float = 5.0, sample_rate: int = 16000) -> None:
        # phrase_time_limit default set to 5s for short commands
        self.duration = duration
        self.sample_rate = sample_rate
        self.model_size = model_size
        # energy threshold used for simple RMS-based silence detection
        # increase slightly from defaults to reduce background noise triggers
        self.energy_threshold = 200

        self._keyboard_usable = sys.stdin.isatty()
        # optional callback to report audio level (0.0-1.0)
        self._level_callback: Optional[Callable[[float], None]] = None
        # adaptive peak used to normalize RMS to a 0.0-1.0 level for UI
        # starts conservatively near the energy threshold
        try:
            self._rms_peak = float(self.energy_threshold)
        except Exception:
            self._rms_peak = 300.0

        if not _HAS_SOUNDDEVICE:
            logger.warning("sounddevice or scipy not available; STT will fall back to keyboard input")

        if not _HAS_FASTER_WHISPER:
            logger.warning("faster-whisper not available; STT will fall back to keyboard input")
            self.model = None
        else:
            # Try to create model with aggressive compute type when possible,
            # falling back to safer types when runtime doesn't support int8_float16.
            try:
                # Prefer a safe compute type (float32) for compatibility on Windows
                try:
                    self.model = WhisperModel(self.model_size, device="auto", compute_type="float32")
                    logger.info("Loaded faster-whisper model (float32): %s", self.model_size)
                except Exception as e:
                    logger.exception("Failed to load faster-whisper model: %s", e)
                    self.model = None
            except Exception as e:
                logger.exception("Unexpected error loading faster-whisper model: %s", e)
                self.model = None

    def _record_to_file(self, out_path: Path, timeout: Optional[float] = None) -> bool:
        """Record audio using sounddevice and write to WAV file. Returns True on success."""
        if not _HAS_SOUNDDEVICE:
            return False

        try:
            duration = timeout or self.duration
            logger.info("Recording audio (max %.1f seconds)", duration)

            # chunked recording with simple RMS-based silence detection
            chunk_size = 0.5  # seconds
            max_chunks = max(1, int(duration / chunk_size))
            chunks = []
            consecutive_silence = 0
            silence_required = 2

            for i in range(max_chunks):
                remaining = duration - (i * chunk_size)
                curr = min(chunk_size, remaining)
                rec = sd.rec(int(curr * self.sample_rate), samplerate=self.sample_rate, channels=1, dtype="int16")
                sd.wait()
                chunks.append(rec)

                # compute simple RMS
                try:
                    samples = rec.flatten().tolist()
                    if samples:
                        mean_sq = sum((int(s) * int(s) for s in samples)) / len(samples)
                        rms = mean_sq ** 0.5
                    else:
                        rms = 0.0
                except Exception:
                    rms = 0.0

                logger.debug("Chunk %d RMS=%.1f", i + 1, rms)

                # notify any registered level callback using an adaptive
                # normalization so the UI waveform responds to recent peaks
                try:
                    if self._level_callback:
                        # update exponential moving peak (decays slowly)
                        try:
                            # decay factor: keep recent peaks for a short time
                            decay = 0.96
                            self._rms_peak = max(self._rms_peak * decay, float(rms))
                        except Exception:
                            self._rms_peak = float(max(self._rms_peak, rms, 1.0))

                        denom = max(self._rms_peak, 1.0)
                        level = float(rms) / float(denom)
                        # gentle amplification for visibility
                        level = min(1.0, level * 1.6)
                        if level < 0.0:
                            level = 0.0
                        try:
                            # send to UI callback
                            self._level_callback(level)
                        except Exception:
                            logger.exception("Level callback raised")
                        logger.debug("Normalized level=%.3f (rms=%.1f peak=%.1f)", level, rms, self._rms_peak)
                except Exception:
                    logger.exception("Failed to call level callback")

                if rms < self.energy_threshold:
                    consecutive_silence += 1
                else:
                    consecutive_silence = 0

                # if we've seen enough silence after initial speech, stop early
                if consecutive_silence >= silence_required and i >= 1:
                    logger.debug("Silence detected; stopping early after %d chunks", i + 1)
                    break

            # combine chunks and write WAV
            try:
                import numpy as _np

                audio = _np.concatenate(chunks, axis=0)
            except Exception:
                # fallback: use last chunk
                audio = chunks[-1]

            wav_write(str(out_path), self.sample_rate, audio)
            logger.info("Saved recording to %s", out_path)
            return True
        except Exception as e:
            logger.exception("Recording failed: %s", e)
            return False

    def _transcribe_file(self, path: Path) -> Optional[str]:
        if not _HAS_FASTER_WHISPER or not self.model:
            return None

        try:
            # Force English for better accuracy on English commands
            segments, info = self.model.transcribe(str(path), beam_size=5, language="en")
            text = "".join(s.text for s in segments).strip()
            return text if text else None
        except Exception as e:
            logger.exception("Transcription failed: %s", e)
            return None

    def listen(self, timeout: Optional[float] = None) -> Optional[str]:
        # allow caller to control keyboard fallback via listen_from_mic wrapper
        """Record and transcribe audio. Returns lowercase text or None.

        If recording/transcription isn't available, falls back to keyboard input.
        """
        # Try recording + transcribing when possible
        if _HAS_SOUNDDEVICE and _HAS_FASTER_WHISPER and self.model:
            # create temporary WAV file
            with tempfile.TemporaryDirectory() as td:
                out = Path(td) / "recording.wav"
                ok = self._record_to_file(out, timeout=timeout)
                if ok:
                    text = self._transcribe_file(out)
                    if text:
                        # normalize common wake-word misrecognitions
                        txt = text.lower().strip()
                        for wrong in ("ejervis", "hrvs", "jairis", "jairis"):
                            if wrong in txt:
                                txt = txt.replace(wrong, "jarvis")

                        # remove common wake words/prefixes if present
                        changed = True
                        while changed:
                            changed = False
                            for w in ("hey jarvis", "hey jairis", "hey", "ok jarvis", "ok", "jarvis"):
                                if txt.startswith(w):
                                    txt = txt[len(w):].strip()
                                    changed = True
                        if not txt:
                            # only wake word spoken
                            logger.debug("Detected wake word only; ignoring")
                            return None

                        logger.info("STT recognized text: %s", txt)
                        return txt

        # No STT result available (keyboard fallback handled by caller)
        return None

        logger.debug("No STT input available")
        return None

    # Backwards-compatible API: older code expects listen_from_mic()
    def listen_from_mic(self, allow_keyboard: bool = False) -> Optional[str]:
        """Compatibility wrapper that optionally allows keyboard fallback.

        By default callers should not fall back to keyboard; the orchestrator
        controls when keyboard input is permitted to avoid too-frequent fallbacks.
        """
        res = self.listen()
        if res:
            return res

        if allow_keyboard and self._keyboard_usable:
            try:
                logger.info("Keyboard fallback: type your command (empty to skip)")
                text = input("> ").strip()
                if not text:
                    return None
                txt = text.lower()
                for wrong in ("ejervis", "hrvs", "jairis"):
                    if wrong in txt:
                        txt = txt.replace(wrong, "jarvis")
                return txt
            except Exception as e:
                logger.warning("Keyboard fallback failed: %s", e)
                self._keyboard_usable = False

        return None

    # public API to register a real-time audio level callback for UI
    def register_level_callback(self, cb: Callable[[float], None]) -> None:
        """Register a callback that receives normalized audio levels (0.0-1.0).

        The callback is invoked from the recording loop and should be
        lightweight. Exceptions in the callback are caught and logged.
        """
        try:
            self._level_callback = cb
        except Exception:
            logger.exception("Failed to register level callback")


def listen() -> Optional[str]:
    stt = SpeechToText()
    return stt.listen()
