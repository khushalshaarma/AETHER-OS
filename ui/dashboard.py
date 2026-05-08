"""Dashboard layout and main widgets.

This is a high-level arrangement of HUD panels: central AI core, conversation
panel, system monitor, quick actions, news and weather. Animations live in
`ui.animations` and widgets in `ui.widgets`.
"""
from __future__ import annotations

import logging
from typing import Optional

try:
    from PySide6 import QtWidgets, QtGui, QtCore
except Exception:
    from PyQt6 import QtWidgets, QtGui, QtCore  # type: ignore

from ui.widgets.core_widget import CoreWidget
from ui.widgets.conversation_widget import ConversationWidget
from ui.widgets.system_widget import SystemWidget
from ui.widgets.quick_actions import QuickActionsWidget
from ui.widgets.reactor_widget import ReactorWidget
from ui.widgets.waveform_widget import WaveformWidget
from ui.widgets.status_widget import StatusWidget
from utils.logger import get_logger

logger = get_logger(__name__)


class Dashboard(QtWidgets.QWidget):
    def __init__(self, orchestrator, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.orch = orchestrator
        self.setObjectName('dashboard')
        self.setStyleSheet("background-color: rgba(0,0,0,0.7);")

        layout = QtWidgets.QGridLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # central core widget (visual reactor)
        # Use ReactorWidget for richer visuals while keeping CoreWidget
        # as a lightweight container for future controls.
        self.reactor = ReactorWidget()
        layout.addWidget(self.reactor, 0, 1, 2, 1)

        # conversation widget
        self.conv = ConversationWidget(self.orch)
        layout.addWidget(self.conv, 0, 0, 1, 1)

        # system monitor
        self.sys = SystemWidget(self.orch)
        layout.addWidget(self.sys, 1, 0, 1, 1)

        # quick actions
        self.qa = QuickActionsWidget(self.orch)
        layout.addWidget(self.qa, 2, 0, 1, 2)

        # bottom status and waveform
        self.status = StatusWidget()
        layout.addWidget(self.status, 3, 0, 1, 1)
        self.wave = WaveformWidget()
        layout.addWidget(self.wave, 3, 1, 1, 1)

        # If STT provides realtime levels, hook them into the waveform via a
        # Qt Signal emitter so callbacks from recorder threads are safely
        # marshalled to the UI thread.
        try:
            if hasattr(self.orch, 'stt') and hasattr(self.orch.stt, 'register_level_callback'):
                class _LevelEmitter(QtCore.QObject):
                    # Use PyQt6's pyqtSignal when available, fall back to
                    # PySide6's Signal. This keeps the emitter compatible
                    # with both bindings while addressing PyQt6's naming.
                    level = getattr(QtCore, "pyqtSignal", getattr(QtCore, "Signal", None))(float)

                self._level_emitter = _LevelEmitter()
                # connect emitter to waveform setter (runs on UI thread)
                self._level_emitter.level.connect(self.wave.set_level)
                # register the emitter's emit method as the STT callback
                try:
                    self.orch.stt.register_level_callback(self._level_emitter.level.emit)
                    logger.debug("Registered STT level callback to waveform")
                except Exception:
                    logger.exception("Failed to register STT level callback")
        except Exception:
            logger.exception("Failed to setup STT -> waveform hookup")

        # right side can host news/weather etc via child widgets
        # placeholder for future expansion

        # connect orchestrator signals: optional
        try:
            # If orchestrator provides signals/updates, connect them
            pass
        except Exception:
            logger.debug("No orchestrator signals available for UI hookup")

        # start UI timers for updates
        self._ui_timer = QtCore.QTimer(self)
        self._ui_timer.timeout.connect(self._tick)
        self._ui_timer.start(500)

    def _tick(self):
        try:
            # poll system stats
            self.sys.update_stats()
            # update conversation view with new messages
            self.conv.refresh()
            # animate core according to state
            state = getattr(self.orch, 'wake_listener', None)
            if state:
                s = state.get_state()
                # update both reactor and status
                try:
                    self.reactor.set_state(s)
                    self.status.set_state(s)
                except Exception:
                    pass
        except Exception:
            logger.exception("Dashboard tick error")
