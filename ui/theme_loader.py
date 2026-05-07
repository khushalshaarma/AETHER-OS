"""Theme loader: applies QSS and registers fonts/icons for the UI.

Provides a single `apply_theme(app)` function that is safe when fonts
or qss are missing.
"""
from __future__ import annotations

import logging
import os

try:
    from PySide6 import QtGui
except Exception:
    from PyQt6 import QtGui  # type: ignore

logger = logging.getLogger(__name__)


def apply_theme(app) -> None:
    base = os.path.join(os.path.dirname(__file__), "themes")
    qss_path = os.path.join(base, "jarvis.qss")
    fonts_dir = os.path.join(os.path.dirname(__file__), "assets", "fonts")

    # Load QSS
    try:
        if os.path.exists(qss_path):
            with open(qss_path, "r", encoding="utf-8") as f:
                qss = f.read()
            app.setStyleSheet(qss)
            logger.info("Applied theme: %s", qss_path)
        else:
            logger.debug("Theme QSS not found: %s", qss_path)
    except Exception:
        logger.exception("Failed to apply QSS theme")

    # Register fonts
    try:
        if os.path.isdir(fonts_dir):
            for fn in os.listdir(fonts_dir):
                if fn.lower().endswith((".ttf", ".otf")):
                    path = os.path.join(fonts_dir, fn)
                    QtGui.QFontDatabase.addApplicationFont(path)
            logger.info("Registered fonts from %s", fonts_dir)
        else:
            logger.debug("Fonts directory missing: %s", fonts_dir)
    except Exception:
        logger.exception("Failed to register application fonts")
