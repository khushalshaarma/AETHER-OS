"""Quick action buttons for launching apps and system tasks."""
from __future__ import annotations

try:
    from PySide6 import QtWidgets, QtCore
except Exception:
    from PyQt6 import QtWidgets, QtCore  # type: ignore

import logging

logger = logging.getLogger(__name__)


class QuickActionsWidget(QtWidgets.QFrame):
    def __init__(self, orchestrator, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.orch = orchestrator
        self.setStyleSheet('background: rgba(8,8,12,0.35); border-radius: 8px;')
        self.layout = QtWidgets.QHBoxLayout(self)
        self.setFixedHeight(90)

        btns = [
            ("Chrome", self.open_chrome),
            ("VSCode", self.open_vscode),
            ("Spotify", self.open_spotify),
            ("Shutdown", self.shutdown),
            ("Screenshot", self.screenshot),
        ]

        for label, cb in btns:
            b = QtWidgets.QPushButton(label)
            b.clicked.connect(cb)
            self.layout.addWidget(b)

    def open_chrome(self):
        try:
            self.orch.route_intent({"intent": "open_app", "parameters": {"app": "chrome"}})
        except Exception:
            logger.exception('open_chrome')

    def open_vscode(self):
        try:
            self.orch.route_intent({"intent": "open_app", "parameters": {"app": "vscode"}})
        except Exception:
            logger.exception('open_vscode')

    def open_spotify(self):
        try:
            self.orch.route_intent({"intent": "open_app", "parameters": {"app": "spotify"}})
        except Exception:
            logger.exception('open_spotify')

    def shutdown(self):
        try:
            self.orch.route_intent({"intent": "shutdown", "parameters": {}})
        except Exception:
            logger.exception('shutdown')

    def screenshot(self):
        try:
            self.orch.route_intent({"intent": "open_app", "parameters": {"app": "screenshot"}})
        except Exception:
            logger.exception('screenshot')
