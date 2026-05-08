"""Status widget showing current Jarvis state (LISTENING/THINKING/SPEAKING)."""
from __future__ import annotations

try:
    from PySide6 import QtWidgets, QtGui, QtCore
except Exception:
    from PyQt6 import QtWidgets, QtGui, QtCore  # type: ignore


class StatusWidget(QtWidgets.QFrame):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setObjectName("statusWidget")
        self.label = QtWidgets.QLabel("IDLE", self)
        self.label.setObjectName("statusLabel")
        # Use a robust access pattern for AlignmentFlag so this works with
        # both PySide6 and PyQt6 (enum nesting differs between bindings).
        self.label.setAlignment(getattr(QtCore.Qt, "AlignmentFlag", QtCore.Qt).AlignCenter)
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(self.label)
        self.setFixedHeight(40)

    def set_state(self, state: str) -> None:
        s = (state or "").upper()
        self.label.setText(s)
        if s == 'LISTENING':
            self.setStyleSheet("background: rgba(0,120,140,0.18); border-radius:6px; color:#9ef0ff;")
        elif s == 'THINKING':
            self.setStyleSheet("background: rgba(40,30,80,0.18); border-radius:6px; color:#c8c8ff;")
        elif s == 'SPEAKING':
            self.setStyleSheet("background: rgba(0,80,60,0.18); border-radius:6px; color:#bfffe8;")
        else:
            self.setStyleSheet("background: rgba(0,0,0,0.0);")
