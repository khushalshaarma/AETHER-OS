"""Centralized logging for Jarvis OS."""
import logging
from logging.handlers import RotatingFileHandler
import os
from typing import Optional
import config

# normalize logs directory path
LOG_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir, "logs"))
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "jarvis.log")


def get_logger(name: str, level: Optional[int] = None) -> logging.Logger:
    """Create or retrieve a configured logger.

    Args:
        name: logger name
        level: optional log level (overrides config)
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    log_level = level or getattr(logging, config.LOG_LEVEL.upper(), logging.DEBUG)
    logger.setLevel(log_level)

    fmt = logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")

    fh = RotatingFileHandler(LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3)
    fh.setFormatter(fmt)
    fh.setLevel(log_level)
    logger.addHandler(fh)

    # enforce UTF-8 encoding for stdout/stderr to avoid Windows Unicode errors
    try:
        import sys
        import io

        stream = sys.stdout
        # wrap the underlying buffer with a UTF-8 TextIOWrapper when
        # stdout isn't already UTF-8 to avoid encoding errors on Windows
        try:
            enc = getattr(sys.stdout, "encoding", None) or ""
            if hasattr(sys.stdout, "buffer") and (not enc or enc.lower() != "utf-8"):
                stream = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True)
        except Exception:
            stream = sys.stdout

        sh = logging.StreamHandler(stream=stream)
    except Exception:
        sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    sh.setLevel(log_level)
    logger.addHandler(sh)

    # avoid duplicate logs when root logger also configured
    logger.propagate = False
    return logger
