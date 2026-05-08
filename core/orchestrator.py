"""Orchestrator: central controller managing the system flow.

Flow: listen -> process_command -> parse_intent -> route -> execute -> speak
"""
from typing import Any, Dict, Callable
from voice.stt import SpeechToText
from voice.tts import TextToSpeech
from brain.ai_engine import AIEngine
from brain.intent_parser import parse_intent
from memory.memory_manager import MemoryManager
from automation import ROUTINES
from actions import app_actions, system_actions, app_control
from utils.logger import get_logger
import time
# UI bridge is imported lazily inside __init__ to avoid importing
# optional GUI dependencies at module import time.

logger = get_logger(__name__)


class Orchestrator:
    """Manage the end-to-end flow of Jarvis OS."""

    def __init__(self) -> None:
        # keep a counter of consecutive voice failures to reduce keyboard fallback
        self._voice_fail_count = 0
        self.stt = SpeechToText()
        self.tts = TextToSpeech()
        self.ai = AIEngine()
        # create conversation manager
        try:
            from conversation.conversation_manager import ConversationManager
            self.conversation = ConversationManager()
        except Exception:
            self.conversation = None
            logger.exception("Failed to initialize ConversationManager")
        self.memory = MemoryManager()

        # action registry
        self.action_map: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {
            "open_url": app_actions.open_url,
            "launch_app": app_actions.launch_app,
            # support both names used across the codebase/AI: "open_app" and "launch_app"
            "open_app": app_actions.launch_app,
            "open_file": system_actions.open_file,
            "shutdown": system_actions.shutdown,
            "sleep": system_actions.sleep,
            "noop": system_actions.noop_action,
            # app_control module
            "app_control": app_control.open_app,
            "list_apps": app_control.list_running_apps,
            "kill_process": app_control.kill_process,
            # routines handled separately
        }
        # Start wake listener in background
        try:
            from voice.wake_listener import WakeListener
            self.wake_listener = WakeListener(self)
            self.wake_listener.start()
        except Exception:
            self.wake_listener = None
            logger.exception("Failed to start WakeListener")
        # UI bridge for notifications: import lazily so missing GUI libs
        # don't prevent the backend from running. If the import fails we
        # keep running headless.
        try:
            from services.ui_bridge import UIBridge  # type: ignore
            try:
                self.ui = UIBridge()
            except Exception:
                self.ui = None
                logger.exception("Failed to initialize UI bridge instance")
        except Exception:
            self.ui = None
            logger.debug("UI bridge not available (GUI dependencies missing)")
        else:
            # If STT offers realtime level callbacks, forward them to the UI
            # bridge as system stats so UI widgets can react to audio levels.
            try:
                if self.ui and hasattr(self.stt, 'register_level_callback'):
                    def _forward_level(lvl: float) -> None:
                        try:
                            stats = {"audio_level": float(lvl)}
                            # UIBridge.emit_stats accepts a dict in both Qt and
                            # non-Qt fallback implementations.
                            try:
                                self.ui.emit_stats(stats)
                            except Exception:
                                # If emit_stats isn't available, try legacy callback
                                if hasattr(self.ui, 'register_stats_callback'):
                                    try:
                                        for cb in getattr(self.ui, '_stats_cbs', []):
                                            cb(stats)
                                    except Exception:
                                        pass
                        except Exception:
                            logger.exception("Failed to forward STT level to UI")

                    try:
                        self.stt.register_level_callback(_forward_level)
                        logger.debug("Registered STT level callback to UI bridge")
                    except Exception:
                        logger.exception("Failed to register STT level callback")
            except Exception:
                logger.exception("Error while wiring STT levels to UI bridge")

    def listen(self) -> str:
        """Capture voice input and return text.

        Returns an empty string on failure.
        """
        # allow keyboard fallback only after two failed voice attempts
        allow_keyboard = self._voice_fail_count >= 2
        text = self.stt.listen_from_mic(allow_keyboard=allow_keyboard)
        if not text:
            logger.warning("No voice input captured")
            self._voice_fail_count += 1
            return ""
        logger.info("User said: %s", text)
        # reset failure count on success
        self._voice_fail_count = 0
        # log usage
        self._append_usage(text)
        return text

    def process_command(self, command: str) -> Dict[str, Any]:
        """Send command to AI, parse intent, and return structured intent.

        Returns fallback intent dict on errors.
        """
        if not command:
            return {"intent": "fallback", "parameters": {}, "response": "I didn't hear anything."}

        # Pre-check for direct system commands to execute immediately
        cmd = command.lower().strip()
        if "open file manager" in cmd or "open filemanager" in cmd or cmd == "open explorer":
            # execute immediately and return intent without calling AI
            try:
                import os

                os.system("explorer")
            except Exception:
                logger.exception("Failed to open file manager")
            return {"intent": "open_app", "parameters": {"app": "file_manager"}, "response": "Opening File Manager"}

        if "open notepad" in cmd or cmd == "notepad":
            try:
                import os

                os.system("notepad")
            except Exception:
                logger.exception("Failed to open notepad")
            return {"intent": "open_app", "parameters": {"app": "notepad"}, "response": "Opening Notepad"}

        if "shutdown" in cmd and "restart" not in cmd:
            try:
                import os

                os.system("shutdown /s /t 1")
            except Exception:
                logger.exception("Failed to initiate shutdown")
            return {"intent": "shutdown", "parameters": {}, "response": "Shutting down the system"}

        if "restart" in cmd or "reboot" in cmd:
            try:
                import os

                os.system("shutdown /r /t 1")
            except Exception:
                logger.exception("Failed to initiate restart")
            return {"intent": "shutdown", "parameters": {}, "response": "Restarting the system"}

        logger.debug("Sending command to AI: %s", command)
        raw = self.ai.process_command(command)
        if raw is None:
            logger.error("AI returned no response")
            return {"intent": "fallback", "parameters": {}, "response": "I'm having trouble reaching the AI service."}

        # AI returns a JSON string; ensure it's parsed safely
        intent = parse_intent(raw)
        # allow parse_intent to return fallback; also support dict returns
        if isinstance(intent, dict):
            return intent
        try:
            # if parse_intent returned a JSON string, parse it
            return parse_intent(intent)
        except Exception:
            return {"intent": "fallback", "parameters": {}, "response": "Sorry, I couldn't understand that."}

    def route_intent(self, intent_obj: Dict[str, Any]) -> Dict[str, Any]:
        """Route parsed intent to the corresponding action or routine.

        Returns action result dict.
        """
        intent = intent_obj.get("intent")
        params = intent_obj.get("parameters", {})

        logger.debug("Routing intent: %s", intent)

        try:
            if intent == "run_routine":
                name = params.get("name")
                if not name:
                    logger.error("run_routine missing name")
                    return {"success": False, "message": "Routine name required"}
                routine = ROUTINES.get(name)
                if not routine:
                    logger.error("Unknown routine: %s", name)
                    return {"success": False, "message": f"Unknown routine {name}"}
                return routine(params)

            action = self.action_map.get(intent)
            if action:
                logger.info("Selected action '%s' for intent '%s'", getattr(action, "__name__", str(action)), intent)
                return action(params)

            logger.warning("No action found for intent: %s", intent)
            return {"success": False, "message": "Unknown intent"}

        except Exception as e:
            logger.exception("Error while routing intent: %s", e)
            return {"success": False, "message": str(e)}

    def speak(self, text: str) -> None:
        """Speak text using TTS and log the spoken response."""
        try:
            self.tts.speak(text)
            logger.info("Spoken response: %s", text)
        except Exception as e:
            logger.exception("Failed to speak: %s", e)

    def _append_usage(self, text: str) -> None:
        try:
            mem = self.memory.load_memory()
            history = mem.get("usage_history", [])
            history.append({"timestamp": time.time(), "command": text})
            self.memory.update_memory({"usage_history": history})
        except Exception:
            logger.exception("Failed to append usage history")
