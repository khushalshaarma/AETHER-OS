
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
    from scipy.io.wavfile import write as wav_write, read as wav_read
    _HAS_SOUNDDEVICE = True
except Exception:
    sd = None  # type: ignore
    wav_write = None  # type: ignore
    wav_read = None  # type: ignore
    _HAS_SOUNDDEVICE = False

try:
    # faster-whisper API
    from faster_whisper import WhisperModel

    _HAS_FASTER_WHISPER = True
except Exception:
    WhisperModel = None  # type: ignore
    _HAS_FASTER_WHISPER = False

try:
    import webrtcvad
    _HAS_WEBRTC_VAD = True
except Exception:
    webrtcvad = None  # type: ignore
    _HAS_WEBRTC_VAD = False

import config
from voice.mic import MIC_LOCK


class SpeechToText:
    """Record audio with sounddevice and transcribe with faster-whisper.

    The class is intentionally lightweight — it selects a small model for
    decent latency. Callers should treat this as potentially blocking;
    consider running `listen()` on a worker thread if you need UI responsiveness.
    """

    def __init__(self, model_size: str = "base", duration: float = 5.0, sample_rate: int = 16000) -> None:
        # phrase_time_limit default set to 5s for short commands
        # duration: max seconds to record before stopping (can stop earlier on silence)
        self.duration = duration
        self.sample_rate = sample_rate
        self.model_size = model_size
        # energy threshold used for simple RMS-based silence detection. We
        # will calibrate per-recording against ambient noise where possible.
        # Lower the default threshold to be more sensitive to speech on
        # quieter microphones or noisy environments.
        self.energy_threshold = 20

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

        MIC_LOCK.acquire()
        try:
            duration = timeout or self.duration
            start_time = time.time()
            logger.info("Recording audio (max %.1f seconds)", duration)

            # Prepare debug audio directory
            try:
                debug_dir = os.path.join(os.path.dirname(__file__), "..", "debug_audio")
                debug_dir = os.path.abspath(debug_dir)
                os.makedirs(debug_dir, exist_ok=True)
            except Exception:
                debug_dir = None

            # Show available input devices and pick a default microphone.
            device = None
            try:
                devs = sd.query_devices()
                info_lines = []
                for idx, dv in enumerate(devs):
                    if dv.get("max_input_channels", 0) > 0:
                        info_lines.append(f"{idx}: {dv.get('name')} (ch={dv.get('max_input_channels')}, sr={dv.get('default_samplerate')})")
                if info_lines:
                    logger.info("Available input devices:\n%s", "\n".join(info_lines))

                # honor env/config override if present
                dev_override = config.AETHER_INPUT_DEVICE
                if dev_override:
                    try:
                        # integer index
                        di = int(dev_override)
                        device = di
                    except Exception:
                        # substring match on device name
                        device = None
                        for idx, dv in enumerate(devs):
                            name = dv.get("name", "")
                            if dev_override.lower() in name.lower():
                                device = idx
                                break

                if device is None:
                    default_dev = sd.default.device
                    if isinstance(default_dev, (list, tuple)) and len(default_dev) > 0:
                        device = default_dev[0]
                    else:
                        device = default_dev

                # if no default or invalid, pick first input-capable device
                if device is None or (isinstance(device, (int, float)) and int(device) < 0):
                    for idx, dv in enumerate(devs):
                        if dv.get("max_input_channels", 0) > 0:
                            device = idx
                            break
                logger.debug("Selected input device: %s", device)
            except Exception:
                logger.exception("Failed to query/select audio devices; proceeding with system default")

            # VAD settings
            frame_ms = 30  # webrtcvad supports 10/20/30ms
            frame_samples = int(self.sample_rate * frame_ms / 1000)
            max_frames = max(1, int(duration * 1000 / frame_ms))
            min_speech_ms = 150
            min_speech_frames = max(1, int(min_speech_ms / frame_ms))
            end_silence_ms = 400
            end_silence_frames = max(1, int(end_silence_ms / frame_ms))

            vad_enabled = config.AETHER_VAD_ENABLED and _HAS_WEBRTC_VAD
            vad = None
            if vad_enabled:
                try:
                    vad = webrtcvad.Vad(1)
                except Exception:
                    vad = None
                    vad_enabled = False

            import numpy as _np

            buffer_frames = []
            speech_started = False
            speech_frames = 0
            silence_frames = 0
            frames_read = 0

            try:
                with sd.InputStream(samplerate=self.sample_rate, device=device, channels=1, dtype="int16") as stream:
                    while frames_read < max_frames:
                        data, overflowed = stream.read(frame_samples)
                        frames_read += 1
                        if overflowed:
                            logger.debug("Input stream overflow detected")
                        arr = _np.array(data, dtype=_np.int16).flatten()

                        # compute simple diagnostics per frame
                        try:
                            mean_amp = float(arr.mean())
                            peak = float(_np.max(_np.abs(arr)))
                            mean_sq = float((_np.float64(arr) * _np.float64(arr)).mean()) if arr.size else 0.0
                            rms = mean_sq ** 0.5
                        except Exception:
                            mean_amp = 0.0
                            peak = 0.0
                            rms = 0.0

                        # VAD decision
                        is_speech = False
                        try:
                            if vad_enabled and vad is not None:
                                is_speech = vad.is_speech(arr.tobytes(), sample_rate=self.sample_rate)
                            else:
                                is_speech = rms > threshold
                        except Exception:
                            is_speech = rms > threshold

                        buffer_frames.append(arr)

                        if not speech_started:
                            if is_speech:
                                speech_started = True
                                speech_frames = 1
                                silence_frames = 0
                                logger.debug("Speech started (frame %d) rms=%.1f peak=%d", frames_read, rms, int(peak))
                            else:
                                # continue waiting
                                continue
                        else:
                            if is_speech:
                                speech_frames += 1
                                silence_frames = 0
                            else:
                                silence_frames += 1

                            if silence_frames >= end_silence_frames and speech_frames >= min_speech_frames:
                                logger.debug("End of speech after %d frames, silence frames=%d", speech_frames, silence_frames)
                                break

            except Exception as e:
                logger.exception("Error during InputStream recording: %s", e)

            if not buffer_frames:
                logger.debug("No audio frames captured")
                return False

            audio_int16 = _np.concatenate(buffer_frames, axis=0).astype(_np.int16)

            # diagnostics
            try:
                duration_rec = len(audio_int16) / float(self.sample_rate)
                peak = float(_np.max(_np.abs(audio_int16))) if audio_int16.size else 0.0
                mean_amp = float(_np.mean(audio_int16)) if audio_int16.size else 0.0
                mean_sq = float((_np.float64(audio_int16) * _np.float64(audio_int16)).mean()) if audio_int16.size else 0.0
                rms = mean_sq ** 0.5
                # zero crossing rate
                if audio_int16.size > 1:
                    zc = int(((audio_int16[:-1] * audio_int16[1:]) < 0).sum())
                    zcr = float(zc) / float(len(audio_int16) - 1)
                else:
                    zcr = 0.0

                logger.debug("Recording stats: duration=%.3fs samples=%d rms=%.3f peak=%d mean=%.3f zcr=%.5f", duration_rec, audio_int16.size, rms, int(peak), mean_amp, zcr)
                logger.debug("First 20 samples: %s", ",".join(str(int(x)) for x in audio_int16[:20]))
            except Exception:
                logger.exception("Failed to compute recording diagnostics")

            # amplify quiet audio and clip
            try:
                audio_float = audio_int16.astype(_np.float32) / 32768.0
                audio_float = audio_float * 10.0
                audio_float = _np.clip(audio_float, -1.0, 1.0)
                audio_out = (audio_float * 32767.0).astype(_np.int16)
            except Exception:
                logger.exception("Failed to amplify/clip audio; falling back to raw int16")
                audio_out = audio_int16

            # Save to given out_path (temporary) and also save debug copy
            try:
                wav_write(str(out_path), self.sample_rate, audio_out)
                logger.info("Saved recording to %s (samples=%d)", out_path, int(audio_out.size))
            except Exception as e:
                logger.exception("Failed to write WAV to %s: %s", out_path, e)
                return False

            if debug_dir:
                try:
                    ts = int(time.time() * 1000)
                    dbg_name = os.path.join(debug_dir, f"recording_{ts}.wav")
                    wav_write(dbg_name, self.sample_rate, audio_out)
                    logger.info("Saved debug recording to %s", dbg_name)
                    # Optional auto-playback
                    if config.AETHER_DEBUG_PLAYBACK:
                        try:
                            try:
                                import pygame
                                pygame.mixer.init()
                                pygame.mixer.music.load(dbg_name)
                                pygame.mixer.music.play()
                                # do not block long here; short sleep to ensure playback starts
                                time.sleep(0.1)
                            except Exception:
                                # fallback to OS default player
                                if sys.platform.startswith("win"):
                                    os.startfile(dbg_name)
                                elif sys.platform == "darwin":
                                    os.system(f'open "{dbg_name}"')
                                else:
                                    os.system(f'xdg-open "{dbg_name}"')
                        except Exception:
                            logger.exception("Failed to autoplay debug recording")
                except Exception:
                    logger.exception("Failed to save debug recording")

            return True
        finally:
            try:
                MIC_LOCK.release()
            except Exception:
                pass

    def _transcribe_file(self, path: Path) -> Optional[str]:
        if not _HAS_FASTER_WHISPER or not self.model:
            return None

        try:
            # Reload WAV from disk to verify integrity before transcription
            try:
                if wav_read is None:
                    logger.warning("scipy.wavfile.read not available; cannot verify WAV before transcription")
                else:
                    sr, data = wav_read(str(path))
                    # sample rate
                    if sr != self.sample_rate:
                        logger.warning("Unexpected sample rate: %d (expected %d)", sr, self.sample_rate)
                        return None
                    # mono check
                    import numpy as _np

                    if data.ndim > 1 and data.shape[1] != 1:
                        logger.warning("Audio is not mono: shape=%s", data.shape)
                        return None
                    if data.size == 0:
                        logger.warning("WAV file empty: %s", path)
                        return None
                    if data.dtype not in (_np.int16, ):  # expecting int16 PCM
                        logger.warning("WAV dtype unexpected: %s", data.dtype)
                        return None
                    if int(_np.max(_np.abs(data))) == 0:
                        logger.warning("WAV appears silent (max amplitude 0): %s", path)
                        return None
            except Exception:
                logger.exception("Failed to verify WAV before transcription")

            # Force English for better accuracy on English commands and use
            # a small beam size for reduced latency.
            segments, info = self.model.transcribe(str(path), beam_size=1, language="en")
            text = " ".join(getattr(s, "text", "") for s in segments).strip()
            if not text or len(text.strip()) < 2:
                logger.warning("Empty or too-short transcription from faster-whisper")
                return None
            logger.info("Transcription result: %s", text)
            return text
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

                        # remove leading wake words/prefixes if present
                        changed = True
                        while changed:
                            changed = False
                            for w in ("hey jarvis", "hey jairis", "hey", "ok jarvis", "ok", "jarvis", "aether"):
                                if txt.startswith(w):
                                    txt = txt[len(w):].strip()
                                    changed = True

                        # final sanity checks
                        if not txt or len(txt.strip()) < 2:
                            # only wake word or too short command spoken
                            logger.debug("Detected wake word only or too-short command; ignoring")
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
