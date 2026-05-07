"""Configuration for Jarvis OS.

Keep secrets out of source control; prefer environment variables.
"""
import os
import logging
from typing import Final

import sys

# Load .env using python-dotenv when available; otherwise fall back to a
# lightweight manual loader so the application can run without the extra
# dependency in simple environments.
_log = logging.getLogger(__name__)
env_path = os.path.join(os.path.dirname(__file__), ".env")
# Require python-dotenv for reliable .env loading in this project
try:
    from dotenv import load_dotenv
except Exception as e:
    raise RuntimeError("python-dotenv is required. Install with: pip install python-dotenv") from e

load_dotenv()
_log.debug(".env loaded with python-dotenv from %s", env_path)

# OpenAI
OPENAI_API_KEY: Final[str] = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL: Final[str] = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")

# Google/Vertex AI (Gemini)
# Read GEMINI_API_KEY from environment variables (populated by .env)
GEMINI_API_KEY: Final[str] = os.getenv("GEMINI_API_KEY", "")
# Default to the newer v1 endpoint and a flash-capable model
GEMINI_MODEL: Final[str] = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
GEMINI_BASE_URL: Final[str] = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1")

# Debug: indicate whether GEMINI key was loaded (do NOT log the key itself)
_log.debug("GEMINI_API_KEY present: %s", bool(GEMINI_API_KEY))

# General
WAKE_WORD: Final[str] = os.getenv("JARVIS_WAKE_WORD", "jarvis")
LOG_LEVEL: Final[str] = os.getenv("JARVIS_LOG_LEVEL", "DEBUG")

# Memory file
BASE_DIR = os.path.dirname(__file__)
MEMORY_PATH: Final[str] = os.path.join(BASE_DIR, "memory", "memory.json")

# AI engine retry policy
MAX_RETRIES: Final[int] = int(os.getenv("JARVIS_MAX_RETRIES", "3"))
RETRY_BACKOFF: Final[float] = float(os.getenv("JARVIS_RETRY_BACKOFF", "1.5"))
