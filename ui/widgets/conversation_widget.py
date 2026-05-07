"""Conversation panel that shows user/Jarvis exchanges with typing animation."""
from __future__ import annotations

try:
    from PySide6 import QtWidgets, QtCore
except Exception:
    from PyQt6 import QtWidgets, QtCore  # type: ignore

import logging
from typing import List

logger = logging.getLogger(__name__)


class ConversationWidget(QtWidgets.QFrame):
    def __init__(self, orchestrator, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.orch = orchestrator
        self.setFixedWidth(420)
        self.setStyleSheet('background: rgba(10,10,10,0.4); border-radius: 8px;')
        self.layout = QtWidgets.QVBoxLayout(self)
        self.view = QtWidgets.QTextEdit(self)
        self.view.setReadOnly(True)
        self.view.setStyleSheet('color: #aaf; background: transparent; border: none;')
        self.layout.addWidget(self.view)

    def refresh(self):
        try:
            # load recent conversation from conversation manager if available
            messages: List[dict] = []
            if hasattr(self.orch, 'conversation') and self.orch.conversation:
                messages = self.orch.conversation.get_context()
            # render messages
            self.view.clear()
            for m in messages:
                role = m.get('role')
                text = m.get('text')
                if role == 'user':
                    self.view.append(f"<div style='color:#7fffd4'>USER: {text}</div>")
                else:
                    self.view.append(f"<div style='color:#66ccff'>JARVIS: {text}</div>")
        except Exception:
            logger.exception("Failed to refresh conversation view")
