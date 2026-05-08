"""Background wake-word listener and command dispatcher.

Runs a low-overhead background thread that listens for configured wake
words and then captures a user command to pass to the orchestrator for
processing. The implementation gracefully degrades when optional audio
backends are missing and auto-recovers from errors.
"""
from __future__ import annotations

import threading
import time
import logging
from typing import Optional

from utils.logger import get_logger
from utils.fuzzy import best_match
from voice.mic import MIC_LOCK
import config

logger = get_logger(__name__)

# Wake words
WAKE_WORDS = [
    "jarvis",
    "hey jarvis",
    "ok jarvis",
    "okay jarvis",
    "aether",
]


class WakeListener:
    # Internal finite states
    STATE_IDLE = "IDLE"
    STATE_WAITING_WAKE = "WAITING_WAKE"
    STATE_RECORDING = "RECORDING_COMMAND"
    STATE_PROCESSING = "PROCESSING"
    STATE_SPEAKING = "SPEAKING"
    STATE_MUTED = "MUTED"
    STATE_SLEEPING = "SLEEPING"

    def __init__(self, orchestrator) -> None:
        self.orch = orchestrator
        self.stt = orchestrator.stt
        self.tts = orchestrator.tts
        # Start in WAITING_WAKE so the listener is receptive to wake words.
        self._state = self.STATE_WAITING_WAKE
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        # attempt to import speech_recognition for lightweight wake detection
        try:
            import speech_recognition as sr  # type: ignore

            self._sr = sr
            logger.debug("speech_recognition available for wake detection")
        except Exception:
            self._sr = None
            logger.debug("speech_recognition not available; falling back to STT for wake detection")

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="WakeListenerThread")
        self._thread.start()
        logger.info("WakeListener started")

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2.0)
        logger.info("WakeListener stopped")

    def is_muted(self) -> bool:
        with self._lock:
            return self._state == self.STATE_MUTED

    def mute(self) -> None:
        with self._lock:
            self._state = self.STATE_MUTED
        logger.info("WakeListener muted")

    def unmute(self) -> None:
        with self._lock:
            self._state = self.STATE_ACTIVE
        logger.info("WakeListener unmuted")

    def sleep(self) -> None:
        with self._lock:
            self._state = self.STATE_SLEEPING
        logger.info("WakeListener sleeping")

    def wake_up(self) -> None:
        with self._lock:
            self._state = self.STATE_WAITING_WAKE
        logger.info("WakeListener woke up")

    def get_state(self) -> str:
        # Return a UI-friendly state string so existing UI widgets that
        # expect values like 'LISTENING'/'SPEAKING' continue to work.
        with self._lock:
            s = self._state

        if s == self.STATE_RECORDING:
            return "LISTENING"
        if s == self.STATE_PROCESSING:
            return "THINKING"
        if s == self.STATE_SPEAKING:
            return "SPEAKING"
        if s == self.STATE_MUTED:
            return "MUTED"
        if s == self.STATE_SLEEPING:
            return "SLEEPING"
        # default/waiting
        return "IDLE"

    def _run(self) -> None:
        logger.debug("WakeListener thread running")
        last_wake = 0.0
        cooldown = 2.0
        while not self._stop_event.is_set():
            try:
                with self._lock:
                    state = self._state

                # Sleeping: no detection
                if state == self.STATE_SLEEPING:
                    time.sleep(1.0)
                    continue

                # Muted: skip detection but remain responsive
                if state == self.STATE_MUTED:
                    time.sleep(0.2)
                    continue

                # Only perform wake detection when explicitly waiting for wake
                if state != self.STATE_WAITING_WAKE:
                    time.sleep(0.05)
                    continue

                # enforce cooldown after recent wake
                if time.time() - last_wake < cooldown:
                    time.sleep(0.05)
                    continue

                text = None
                # Acquire global mic lock to prevent concurrent mic access
                with MIC_LOCK:
                    try:
                        if self._sr:
                            # Use speech_recognition as a lightweight detector when available
                            r = self._sr.Recognizer()
                            with self._sr.Microphone() as src:
                                r.adjust_for_ambient_noise(src, duration=0.4)
                                audio = r.listen(src, timeout=3, phrase_time_limit=2)
                            try:
                                text = r.recognize_sphinx(audio).lower()
                            except Exception:
                                try:
                                    text = r.recognize_google(audio).lower()
                                except Exception:
                                    text = None
                        else:
                            # Fallback to STT with short timeout (may be slower but more robust)
                            text = self.stt.listen(timeout=2)
                    except Exception as e:
                        logger.debug("Wake detection listen error: %s", e)
                        text = None

                if not text:
                    # no speech detected
                    time.sleep(0.05)
                    continue

                logger.debug("WakeListener heard: %s", text)

                # check for wake words
                txt = text.lower().strip()
                is_wake = any(word in txt for word in WAKE_WORDS)
                if not is_wake:
                    is_wake = best_match(txt, WAKE_WORDS, threshold=0.65)

                if not is_wake:
                    # not a wake word; continue listening
                    time.sleep(0.05)
                    continue

                # We detected a wake word — transition to recording state
                logger.info("Wake word detected: %s", txt)
                last_wake = time.time()
                with self._lock:
                    self._state = self.STATE_RECORDING

                # notify UI
                try:
                    if hasattr(self.orch, 'ui') and self.orch.ui is not None:
                        try:
                            self.orch.ui.emit_state('listening')
                        except Exception:
                            logger.debug("Failed to emit UI listening state")
                except Exception:
                    logger.exception("UI state emission failed")

                # handle quick control phrases in the wake phrase
                cmd = txt
                if "stop listening" in cmd or "stop" in cmd:
                    self.sleep()
                    self._speak_if_allowed("Going to sleep. Say 'Jarvis wake up' to resume.")
                    with self._lock:
                        self._state = self.STATE_WAITING_WAKE
                    continue
                if "sleep" in cmd and "wake" not in cmd:
                    self.sleep()
                    self._speak_if_allowed("Entering sleep mode.")
                    with self._lock:
                        self._state = self.STATE_WAITING_WAKE
                    continue
                if "mute" in cmd and "unmute" not in cmd:
                    self.mute()
                    self._speak_if_allowed("Muted. I will not speak until you unmute me.")
                    with self._lock:
                        self._state = self.STATE_WAITING_WAKE
                    continue
                if "unmute" in cmd or "wake up" in cmd or "wakeup" in cmd:
                    self.unmute()
                    self._speak_if_allowed("Unmuted. I'm listening.")
                    with self._lock:
                        self._state = self.STATE_WAITING_WAKE
                    continue

                # Confirm and capture full command
                self._speak_if_allowed("Yes sir?")

                # Capture command while holding MIC_LOCK to prevent others using mic
                command = None
                with MIC_LOCK:
                    try:
                        # allow keyboard fallback only when explicitly requested
                        command = self.stt.listen_from_mic(allow_keyboard=True)
                    except Exception as e:
                        logger.exception("Error capturing command after wake: %s", e)
                        command = None

                if not command:
                    logger.debug("No command captured after wake word")
                    with self._lock:
                        # return to waiting state after cooldown
                        self._state = self.STATE_WAITING_WAKE
                    time.sleep(cooldown)
                    continue

                logger.info("WakeListener detected command: %s", command)

                # Process command
                with self._lock:
                    self._state = self.STATE_PROCESSING
                try:
                    intent = self.orch.process_command(command)
                    logger.info("Parsed intent: %s", intent)
                    res = self.orch.route_intent(intent)
                    logger.info("Action result: %s", res)
                except Exception as e:
                    logger.exception("Error processing command: %s", e)

                # Speak response if not muted
                with self._lock:
                    self._state = self.STATE_SPEAKING
                try:
                    if not self.is_muted():
                        resp = intent.get("response", "")
                        logger.info("Assistant response: %s", resp)
                        self.orch.speak(resp)
                except Exception:
                    logger.exception("Failed to speak response")

                # Return to waiting state with cooldown to prevent re-trigger
                with self._lock:
                    if self._state != self.STATE_MUTED:
                        self._state = self.STATE_WAITING_WAKE
                last_wake = time.time()
                time.sleep(cooldown)

            except Exception as e:
                logger.exception("WakeListener fatal error, restarting loop: %s", e)
                time.sleep(1.0)

        logger.debug("WakeListener thread exiting")

    def _speak_if_allowed(self, text: str) -> None:
        try:
            if not self.is_muted():
                self.orch.speak(text)
        except Exception:
            logger.exception("Failed to speak: %s", text)
