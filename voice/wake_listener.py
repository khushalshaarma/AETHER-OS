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

logger = get_logger(__name__)

# Wake words
WAKE_WORDS = ("hey jarvis", "okay jarvis", "jarvis")


class WakeListener:
    STATE_ACTIVE = "ACTIVE"
    STATE_MUTED = "MUTED"
    STATE_SLEEPING = "SLEEPING"
    STATE_LISTENING = "LISTENING"

    def __init__(self, orchestrator) -> None:
        self.orch = orchestrator
        self.stt = orchestrator.stt
        self.tts = orchestrator.tts
        self._state = self.STATE_ACTIVE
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
            self._state = self.STATE_ACTIVE
        logger.info("WakeListener woke up")

    def get_state(self) -> str:
        with self._lock:
            return self._state

    def _run(self) -> None:
        logger.debug("WakeListener thread running")
        while not self._stop_event.is_set():
            try:
                state = self.get_state()
                if state == self.STATE_SLEEPING:
                    time.sleep(1.0)
                    continue

                # Listen for a short phrase to detect wake word
                text = None
                try:
                    if self._sr:
                        # Use speech_recognition when available for lightweight detection
                        r = self._sr.Recognizer()
                        with self._sr.Microphone() as src:
                            r.adjust_for_ambient_noise(src, duration=0.5)
                            audio = r.listen(src, timeout=3, phrase_time_limit=2)
                        try:
                            # prefer offline recognizer if available
                            text = r.recognize_sphinx(audio).lower()
                        except Exception:
                            try:
                                text = r.recognize_google(audio).lower()
                            except Exception:
                                text = None
                    else:
                        # Fallback to the slower STT path with a short timeout
                        text = self.stt.listen(timeout=2)
                except Exception as e:
                    logger.debug("Wake detection listen error: %s", e)
                    text = None

                if not text:
                    # no speech detected
                    continue

                logger.debug("WakeListener heard: %s", text)

                # quick check for exact or fuzzy match
                txt = text.lower().strip()
                # if wake word detected
                if any(w in txt for w in WAKE_WORDS) or best_match(txt, WAKE_WORDS, threshold=0.6):
                    # handle special commands embedded in wake phrase
                    # e.g., "jarvis mute" or "jarvis stop listening"
                    cmd = txt
                    if "stop listening" in cmd or "stop" in cmd:
                        self.sleep()
                        self._speak_if_allowed("Going to sleep. Say 'Jarvis wake up' to resume.")
                        continue
                    if "sleep" in cmd and "wake" not in cmd:
                        self.sleep()
                        self._speak_if_allowed("Entering sleep mode.")
                        continue
                    if "mute" in cmd and "unmute" not in cmd:
                        self.mute()
                        self._speak_if_allowed("Muted. I will not speak until you unmute me.")
                        continue
                    if "unmute" in cmd or "wake up" in cmd or "wakeup" in cmd:
                        self.unmute()
                        self._speak_if_allowed("Unmuted. I'm listening.")
                        continue

                    # otherwise, capture a full command
                    with self._lock:
                        self._state = self.STATE_LISTENING

                    self._speak_if_allowed("Yes?")

                    # capture the command (longer timeout)
                    try:
                        command = self.stt.listen_from_mic(allow_keyboard=True)
                    except Exception as e:
                        logger.exception("Error capturing command after wake: %s", e)
                        command = None

                    if not command:
                        logger.debug("No command captured after wake word")
                        with self._lock:
                            self._state = self.STATE_ACTIVE
                        continue

                    logger.info("WakeListener detected command: %s", command)

                    # process command through orchestrator
                    try:
                        intent = self.orch.process_command(command)
                        # log parsed intent and selected action
                        logger.debug("Parsed intent: %s", intent)
                        res = self.orch.route_intent(intent)
                        logger.debug("Action result: %s", res)
                        # speak the AI-provided response unless muted
                        if not self.is_muted():
                            try:
                                self.orch.speak(intent.get("response", ""))
                            except Exception:
                                logger.exception("Failed to speak response")
                    except Exception as e:
                        logger.exception("Error processing command: %s", e)

                    with self._lock:
                        # return to active listening state
                        if self._state != self.STATE_MUTED:
                            self._state = self.STATE_ACTIVE

                # small sleep to avoid busy loop
                time.sleep(0.1)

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
