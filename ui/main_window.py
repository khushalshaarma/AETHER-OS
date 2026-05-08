"""Main Qt window for Jarvis OS dashboard.

This module creates a fullscreen, animated dashboard and provides a UI
bridge to the backend orchestrator. The UI uses PySide6 when available
and falls back to PyQt6.
"""
from __future__ import annotations

import sys
import logging
from typing import Optional

try:
    from PySide6 import QtWidgets, QtCore, QtGui
    PYSIDE = True
except Exception:
    from PyQt6 import QtWidgets, QtCore, QtGui  # type: ignore
    PYSIDE = False

from ui.dashboard import Dashboard
from utils.logger import get_logger
from ui.theme_loader import apply_theme
from services import audio_fx

logger = get_logger(__name__)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, orchestrator, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.orch = orchestrator
        self.setWindowTitle("Jarvis OS")
        # Use robust enum access for WindowType and WidgetAttribute to
        # support differences between PySide6 and PyQt6 enum locations.
        try:
            win_type = getattr(QtCore.Qt, "WindowType", QtCore.Qt).FramelessWindowHint
            self.setWindowFlag(win_type)
        except Exception:
            # fallback: try attribute directly
            try:
                self.setWindowFlag(QtCore.Qt.FramelessWindowHint)
            except Exception:
                pass

        try:
            wa = getattr(QtCore.Qt, "WidgetAttribute", QtCore.Qt).WA_TranslucentBackground
            self.setAttribute(wa)
        except Exception:
            try:
                self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
            except Exception:
                pass
        self.showFullScreen()

        try:
            self.dashboard = Dashboard(self.orch)
            self.setCentralWidget(self.dashboard)
        except Exception:
            logger.exception("Failed to initialize dashboard UI")

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        try:
            logger.info("MainWindow closing")
            # gracefully stop wake listener if present
            if hasattr(self.orch, 'wake_listener') and self.orch.wake_listener:
                try:
                    self.orch.wake_listener.stop()
                except Exception:
                    logger.exception("Failed to stop wake listener")
        except Exception:
            logger.exception("Error during MainWindow close")
        super().closeEvent(event)


def run_ui(orchestrator):
    app = QtWidgets.QApplication(sys.argv)
    try:
        apply_theme(app)
    except Exception:
        logger.exception("Failed to apply UI theme")

    try:
        # play startup sound if available (non-blocking)
        try:
            audio_fx.play_startup()
        except Exception:
            logger.debug("Audio FX startup play failed or missing")
    except Exception:
        logger.exception("Error during UI startup audio")
    win = MainWindow(orchestrator)
    win.show()
    # Return the QApplication exit code instead of calling sys.exit so
    # the caller can decide how to run the UI (main thread, background
    # thread, or separate process). This makes it safer to attempt a
    # non-blocking UI auto-launch from the backend while ensuring a
    # graceful fallback if Qt cannot initialize in this environment.
    return app.exec()
