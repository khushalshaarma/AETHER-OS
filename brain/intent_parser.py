"""Parses AI engine JSON output into validated intents.

Provides safe fallback on parse/validation errors.
"""
from typing import Any, Dict
import json
from utils.logger import get_logger

logger = get_logger(__name__)


REQUIRED_FIELDS = {"intent", "parameters", "response"}


def parse_intent(ai_text: str) -> Dict[str, Any]:
    """Parse and validate AI JSON response.

    Returns a dict with keys: intent, parameters, response.
    If parsing/validation fails, returns a safe fallback intent.
    """
    try:
        # accept either dict or JSON string
        if isinstance(ai_text, dict):
            obj = ai_text
        else:
            obj = json.loads(ai_text)

        if not isinstance(obj, dict):
            raise ValueError("AI output not a JSON object")
        if not REQUIRED_FIELDS.issubset(obj.keys()):
            missing = REQUIRED_FIELDS - set(obj.keys())
            raise ValueError(f"Missing required fields: {missing}")

        intent = obj.get("intent")
        parameters = obj.get("parameters") or {}
        response = obj.get("response") or ""

        if not isinstance(intent, str) or not isinstance(parameters, dict) or not isinstance(response, str):
            raise ValueError("Field types are invalid")

        logger.info("Parsed intent: %s", intent)
        return {"intent": intent, "parameters": parameters, "response": response}

    except json.JSONDecodeError as e:
        logger.exception("Failed to decode AI JSON: %s", e)
    except Exception as e:
        logger.exception("Invalid AI intent format: %s", e)

    logger.warning("Falling back to safe conversation intent")
    return {"intent": "conversation", "parameters": {}, "response": "Sorry Khushal, I didn't understand that."}
