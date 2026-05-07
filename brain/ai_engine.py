"""AI engine that talks to LLM backends and enforces JSON output format.

This module prefers Google Generative Language (Gemini) when a GEMINI_API_KEY
is present; otherwise it falls back to OpenAI (if configured). The Gemini
integration uses the REST `generateContent` endpoint with the exact JSON
shape required by the API and the `requests` library.

The engine enforces a strict JSON schema from the model and provides
rule-based fallbacks for critical system commands so the assistant can
operate even when the LLM is unavailable.
"""
from typing import Dict, Optional, Tuple
import time
import json
import difflib
from utils.logger import get_logger
import config

# openai is optional for offline/local testing. Import defensively and provide
# a simple stub that returns a fallback response when not installed.
try:
    import openai  # type: ignore
    _HAS_OPENAI = True
except Exception:
    openai = None  # type: ignore
    _HAS_OPENAI = False

logger = get_logger(__name__)

# Forbidden intents (model must not emit these)
_FORBIDDEN_INTENTS = {"set_personality"}

# Fallback JSON when model fails validation — conversation fallback per spec
_FALLBACK_OBJ = {"intent": "conversation", "parameters": {}, "response": "Sorry Khushal, I didn't understand that."}
_FALLBACK_JSON = json.dumps(_FALLBACK_OBJ)


_SYSTEM_PROMPT = (
    "You are Jarvis, a smart AI assistant.\n\n"
    "Understand the user intent. If it's a system command, respond briefly. Otherwise respond conversationally.\n\n"
    "Convert user input into STRICT JSON format following this schema:\n\n"
    "{\n  \"intent\": \"...\",\n  \"parameters\": {},\n  \"response\": \"...\"\n}\n\n"
    "Rules:\n"
    "- ALWAYS return valid JSON only (no surrounding backticks or markdown)\n"
    "- No explanation text besides the JSON\n"
    "- Keep replies short and, when appropriate, confirm the action (e.g., 'Opening File Manager')\n\n"
    "Examples:\n"
    "User: open chrome\n"
    "→ {\"intent\":\"open_app\",\"parameters\":{\"app\":\"chrome\"},\"response\":\"Opening Chrome\"}\n"
    "User: open file manager\n"
    "→ {\"intent\":\"open_app\",\"parameters\":{\"app\":\"file_manager\"},\"response\":\"Opening File Manager\"}\n"
    "User: shutdown system\n"
    "→ {\"intent\":\"shutdown\",\"parameters\":{},\"response\":\"Shutting down the system\"}\n"
    "User: hello\n"
    "→ {\"intent\":\"conversation\",\"parameters\":{},\"response\":\"Hello. How can I help?\"}\n"
)


def _extract_text_from_response(resp: Dict) -> Optional[str]:
    """Defensive extraction of assistant text from OpenAI response object/dict."""
    try:
        choices = getattr(resp, "choices", None) or resp.get("choices")
        if not choices:
            return None
        first = choices[0]
        message = first.get("message") if isinstance(first, dict) else getattr(first, "message")
        if not message:
            return None
        text = (message.get("content") if isinstance(message, dict) else getattr(message, "content"))
        return text.strip() if isinstance(text, str) else None
    except Exception:
        logger.exception("Failed to extract text from OpenAI response")
        return None


def _validate_json_text(text: str) -> Tuple[bool, Optional[Dict]]:
    """Validate that text is strict JSON matching the required schema.

    Returns (True, dict) on success, (False, None) on failure.
    """
    try:
        obj = json.loads(text)
        if not isinstance(obj, dict):
            logger.debug("AI output parsed but not an object")
            return False, None

        # required keys
        if not {"intent", "parameters", "response"}.issubset(obj.keys()):
            logger.debug("AI output missing required keys: %s", obj.keys())
            return False, None

        intent = obj.get("intent")
        params = obj.get("parameters")
        response = obj.get("response")

        if not isinstance(intent, str) or not isinstance(params, dict) or not isinstance(response, str):
            logger.debug("AI output field types invalid: %s, %s, %s", type(intent), type(params), type(response))
            return False, None

        # reject forbidden intent names
        if intent in _FORBIDDEN_INTENTS or "personality" in intent.lower():
            logger.warning("AI produced forbidden intent: %s", intent)
            return False, None

        # passed all checks
        return True, obj
    except json.JSONDecodeError:
        logger.debug("AI output is not valid JSON")
        return False, None
    except Exception:
        logger.exception("Unexpected error validating AI JSON")
        return False, None


class AIEngine:
    """Wraps OpenAI interactions with enforced system persona and JSON validation."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None) -> None:
        self.api_key = api_key or config.OPENAI_API_KEY
        self.model = model or config.OPENAI_MODEL
        # Decide default backend: prefer Gemini when configured, else OpenAI
        if bool(config.GEMINI_API_KEY):
            self.backend = "gemini"
        elif _HAS_OPENAI and self.api_key:
            self.backend = "openai"
        else:
            self.backend = "none"

        if self.backend == "none":
            logger.warning("No LLM backend configured (OpenAI or Gemini key missing); AI calls will return fallback responses")

        # configure openai if available
        if _HAS_OPENAI and openai is not None:
            try:
                openai.api_key = self.api_key
            except Exception:
                logger.warning("Failed to assign api_key to openai; continuing with defensive fallback")

        # We use the REST API (requests) for Gemini; no google.generativeai
        # library configuration is required.

        logger.info("AIEngine selected backend: %s", self.backend)

    def process_command(self, command: str) -> Dict:
        """Send command to the selected LLM backend and return a parsed intent dict.

        This returns a dict following the schema: {intent, parameters, response}.
        On any failure we return a safe fallback conversation intent.
        """
        if not command or not command.strip():
            return _FALLBACK_OBJ

        # messages always include the system persona prompt first
        user_message_text = command

        validation_attempts = 0
        max_validation_attempts = 1  # retry once on invalid JSON

        api_attempts = 0

        # Backend selection
        if self.backend == "gemini":
            # Simple, robust Gemini REST flow using `requests` only.
            # Keep retry logic simple: allow up to 2 retries (3 attempts total).
            max_retries = 2
            prompt_text = _SYSTEM_PROMPT + "\n\nUser: " + command

            from services.gemini_service import generate_content

            for attempt in range(max_retries + 1):
                try:
                    logger.debug("Gemini REST attempt %d (validation attempt %d)", attempt + 1, validation_attempts)
                    # use the service module which centralizes Gemini REST usage
                    text = generate_content(prompt_text, timeout=20, retries=0)

                    if not text:
                        logger.warning("Empty text returned from Gemini on attempt %d", attempt + 1)
                        raise ValueError("Empty model output")

                    valid, obj = _validate_json_text(text)
                    if valid:
                        logger.info("Gemini produced valid JSON intent: %s", obj.get("intent"))
                        return obj

                    # invalid JSON -> allow one validation retry
                    if validation_attempts < max_validation_attempts:
                        validation_attempts += 1
                        logger.warning("Invalid JSON from Gemini, retrying validation attempt %d", validation_attempts)
                        time.sleep(config.RETRY_BACKOFF * validation_attempts)
                        continue

                    logger.error("Gemini returned invalid JSON after validation attempts")
                    fb = self._rule_based_fallback(command)
                    if fb:
                        return fb
                    return _FALLBACK_OBJ

                except Exception as e:
                    logger.exception("Gemini API/network error on attempt %d: %s", attempt + 1, e)
                    if attempt >= max_retries:
                        logger.error("Gemini failed after %d attempts", attempt + 1)
                        fb = self._rule_based_fallback(command)
                        if fb:
                            return fb
                        return _FALLBACK_OBJ
                    time.sleep(config.RETRY_BACKOFF * (attempt + 1))
                    continue

        # Otherwise use OpenAI (existing behavior)
        while True:
            try:
                api_attempts += 1
                logger.debug("OpenAI call attempt %d (validation attempt %d)", api_attempts, validation_attempts)
                resp = openai.ChatCompletion.create(
                    model=self.model,
                    messages=[{"role": "system", "content": _SYSTEM_PROMPT}, {"role": "user", "content": user_message_text}],
                    temperature=0.2,
                    max_tokens=400,
                )

                text = _extract_text_from_response(resp)
                if not text:
                    logger.warning("Empty text returned from model")
                    raise ValueError("Empty model output")

                valid, obj = _validate_json_text(text)
                if valid:
                    logger.info("AI produced valid JSON intent: %s", obj.get("intent"))
                    return obj

                # invalid JSON -> retry once
                if validation_attempts < max_validation_attempts:
                    validation_attempts += 1
                    logger.warning("Invalid JSON from model, retrying (validation attempt %d)", validation_attempts)
                    time.sleep(config.RETRY_BACKOFF * validation_attempts)
                    continue

                logger.error("Model returned invalid JSON after %d validation attempts", validation_attempts + 1)
                # rule-based fallback
                fb = self._rule_based_fallback(command)
                if fb:
                    return fb
                return _FALLBACK_OBJ

            except Exception as e:
                logger.exception("OpenAI API or network error: %s", e)
                if api_attempts >= config.MAX_RETRIES:
                    logger.error("OpenAI failed after %d attempts", api_attempts)
                    fb = self._rule_based_fallback(command)
                    if fb:
                        return fb
                    return _FALLBACK_OBJ
                time.sleep(config.RETRY_BACKOFF * api_attempts)
                continue

    def _call_gemini(self, command: str) -> Optional[str]:
        """Call Gemini generateContent REST endpoint and return the assistant text.

        Uses requests exclusively. On any failure the function logs the HTTP
        status and full response text (for debugging) and returns None so the
        caller may fall back to rule-based handlers.
        """
        prompt_text = command
        url = f"{config.GEMINI_BASE_URL}/models/{config.GEMINI_MODEL}:generateContent?key={config.GEMINI_API_KEY}"
        body = {"contents": [{"parts": [{"text": prompt_text}] }]}

        try:
            import requests  # type: ignore
        except Exception:
            logger.exception("requests library is required for Gemini REST calls")
            return None

        try:
            headers = {"Content-Type": "application/json"}
            resp = requests.post(url, json=body, headers=headers, timeout=20)
        except Exception as e:
            logger.exception("Network error while calling Gemini: %s", e)
            return None

        # Log non-2xx responses with full body for debugging
        if resp.status_code < 200 or resp.status_code >= 300:
            try:
                body_text = resp.text
            except Exception:
                body_text = "<unable to read body>"
            logger.error("Gemini HTTP error %d", resp.status_code)
            logger.error("Gemini response body: %s", body_text)
            return None

        try:
            data = resp.json()
        except Exception as e:
            logger.exception("Failed to decode Gemini JSON response: %s", e)
            logger.error("Raw Gemini response: %s", resp.text)
            return None

        # safe extraction per required path
        try:
            candidates = data.get("candidates") if isinstance(data, dict) else None
            if not candidates or not isinstance(candidates, list):
                logger.error("Gemini response missing candidates: %s", data)
                logger.error("Raw Gemini response: %s", resp.text)
                return None

            first = candidates[0]
            if not isinstance(first, dict):
                logger.error("Gemini candidate unexpected type: %s", type(first))
                logger.error("Raw Gemini response: %s", resp.text)
                return None

            content = first.get("content")
            if not content or not isinstance(content, dict):
                logger.error("Gemini candidate missing content: %s", first)
                logger.error("Raw Gemini response: %s", resp.text)
                return None

            parts = content.get("parts")
            if not parts or not isinstance(parts, list) or not parts:
                logger.error("Gemini content missing parts: %s", content)
                logger.error("Raw Gemini response: %s", resp.text)
                return None

            p0 = parts[0]
            if not isinstance(p0, dict):
                logger.error("Gemini part[0] unexpected type: %s", type(p0))
                logger.error("Raw Gemini response: %s", resp.text)
                return None

            text = p0.get("text")
            if not isinstance(text, str):
                logger.error("Gemini part[0] missing text: %s", p0)
                logger.error("Raw Gemini response: %s", resp.text)
                return None

            return text.strip()
        except Exception as e:
            logger.exception("Unexpected error parsing Gemini response: %s", e)
            logger.error("Raw Gemini response: %s", resp.text)
            return None

    def _rule_based_fallback(self, command: str) -> Optional[Dict]:
        """Simple rule-based fallback mapping for critical commands."""
        try:
            cmd = (command or "").lower().strip()

            # quick exact/substring checks first
            if any(k in cmd for k in ("file manager", "filemanager", "explorer")):
                return {"intent": "open_app", "parameters": {"app": "file_manager"}, "response": "Opening file manager, Khushal."}
            if "notepad" in cmd or "open notes" in cmd:
                return {"intent": "open_app", "parameters": {"app": "notepad"}, "response": "Opening Notepad, Khushal."}
            if "chrome" in cmd and "open" in cmd:
                return {"intent": "open_app", "parameters": {"app": "chrome"}, "response": "Opening Chrome, Khushal."}
            if "youtube" in cmd and "open" in cmd:
                return {"intent": "open_url", "parameters": {"url": "https://www.youtube.com"}, "response": "Opening YouTube, Khushal."}
            if ("shutdown" in cmd or "shut down" in cmd) and "restart" not in cmd:
                return {"intent": "shutdown", "parameters": {}, "response": "Shutting down the system, Khushal."}
            if "restart" in cmd or "reboot" in cmd:
                return {"intent": "shutdown", "parameters": {}, "response": "Restarting the system, Khushal."}
            if "sleep" in cmd or "suspend" in cmd:
                return {"intent": "sleep", "parameters": {}, "response": "Putting the system to sleep, Khushal."}

            # fuzzy matching for common commands (tolerant to STT errors)
            phrases = {
                "open file manager": {"intent": "open_app", "parameters": {"app": "file_manager"}, "response": "Opening file manager, Khushal."},
                "open chrome": {"intent": "open_app", "parameters": {"app": "chrome"}, "response": "Opening Chrome, Khushal."},
                "open notepad": {"intent": "open_app", "parameters": {"app": "notepad"}, "response": "Opening Notepad, Khushal."},
                "open vscode": {"intent": "open_app", "parameters": {"app": "vscode"}, "response": "Opening VSCode, Khushal."},
                "open youtube": {"intent": "open_url", "parameters": {"url": "https://www.youtube.com"}, "response": "Opening YouTube, Khushal."},
                "shutdown pc": {"intent": "shutdown", "parameters": {}, "response": "Shutting down the system, Khushal."},
                "restart pc": {"intent": "shutdown", "parameters": {}, "response": "Restarting the system, Khushal."},
                "sleep pc": {"intent": "sleep", "parameters": {}, "response": "Putting the system to sleep, Khushal."},
            }

            best = None
            best_score = 0.0
            for phrase in phrases.keys():
                # compute similarity; using SequenceMatcher provides a tolerant metric
                score = difflib.SequenceMatcher(None, cmd, phrase).ratio()
                if score > best_score:
                    best_score = score
                    best = phrase

            # threshold tuned for short recognition phrases
            if best and best_score >= 0.6:
                logger.debug("Fuzzy matched '%s' -> '%s' (score %.2f)", cmd, best, best_score)
                return phrases[best]

        except Exception:
            logger.exception("Error in rule-based fallback")
        return None
