"""UI bridge: thread-safe events for backend -> UI communication.

This module prefers a Qt-based QObject with Signals when PySide6 or
PyQt6 is available. If neither Qt binding is installed the bridge will
fall back to a lightweight callback-based implementation so the backend
can continue to run without GUI dependencies.
"""
from __future__ import annotations

import logging
from typing import Any, Callable, List

logger = logging.getLogger(__name__)

# Attempt to import QtCore from PySide6 or PyQt6. If neither is
# available we provide a no-Qt fallback that won't raise on import.
QtCore = None
Signal = None
try:
    from PySide6 import QtCore as _QtCore  # type: ignore
    QtCore = _QtCore
    # Prefer Signal (PySide6) but also accept pyqtSignal if present
    Signal = getattr(QtCore, "Signal", getattr(QtCore, "pyqtSignal", None))
except Exception:
    try:
        from PyQt6 import QtCore as _QtCore  # type: ignore
        QtCore = _QtCore
        # PyQt6 exposes pyqtSignal rather than Signal
        Signal = getattr(QtCore, "pyqtSignal", getattr(QtCore, "Signal", None))
    except Exception:
        QtCore = None
        Signal = None


if QtCore is not None and Signal is not None:
    class UIBridge(QtCore.QObject):
        """Qt-backed bridge exposing signals for UI code to connect to."""

        state_changed = Signal(str)
        new_message = Signal(dict)
        system_stats = Signal(dict)

        def __init__(self):
            super().__init__()

        def emit_state(self, state: str) -> None:
            try:
                self.state_changed.emit(state)
            except Exception:
                logger.exception("Failed to emit state_changed")

        def emit_message(self, msg: dict) -> None:
            try:
                self.new_message.emit(msg)
            except Exception:
                logger.exception("Failed to emit new_message")

        def emit_stats(self, stats: dict) -> None:
            try:
                self.system_stats.emit(stats)
            except Exception:
                logger.exception("Failed to emit system_stats")


else:
    class UIBridge:
        """Fallback bridge used when Qt is not installed.

        Allows callback registration so non-Qt code (or tests) can still
        observe events. Methods are no-ops by default and only log when
        invoked.
        """

        def __init__(self):
            self._state_cbs: List[Callable[[str], None]] = []
            self._message_cbs: List[Callable[[dict], None]] = []
            self._stats_cbs: List[Callable[[dict], None]] = []

        # Registration helpers for consumers that want callbacks instead of signals
        def register_state_callback(self, cb: Callable[[str], None]) -> None:
            try:
                self._state_cbs.append(cb)
            except Exception:
                logger.exception("Failed to register state callback")

        def register_message_callback(self, cb: Callable[[dict], None]) -> None:
            try:
                self._message_cbs.append(cb)
            except Exception:
                logger.exception("Failed to register message callback")

        def register_stats_callback(self, cb: Callable[[dict], None]) -> None:
            try:
                self._stats_cbs.append(cb)
            except Exception:
                logger.exception("Failed to register stats callback")

        def emit_state(self, state: str) -> None:
            logger.debug("UIBridge (no-qt) emit_state: %s", state)
            for cb in list(self._state_cbs):
                try:
                    cb(state)
                except Exception:
                    logger.exception("State callback failed")

        def emit_message(self, msg: dict) -> None:
            logger.debug("UIBridge (no-qt) emit_message: %s", msg)
            for cb in list(self._message_cbs):
                try:
                    cb(msg)
                except Exception:
                    logger.exception("Message callback failed")

        def emit_stats(self, stats: dict) -> None:
            logger.debug("UIBridge (no-qt) emit_stats: %s", stats)
            for cb in list(self._stats_cbs):
                try:
                    cb(stats)
                except Exception:
                    logger.exception("Stats callback failed")
