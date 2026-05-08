"""Central AI core widget: animated reactor and state-driven visuals."""
from __future__ import annotations

try:
    from PySide6 import QtWidgets, QtGui, QtCore
except Exception:
    from PyQt6 import QtWidgets, QtGui, QtCore  # type: ignore

import logging

logger = logging.getLogger(__name__)


class CoreWidget(QtWidgets.QFrame):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFixedSize(600, 600)
        self.setStyleSheet("background: rgba(10,10,15,0.3); border-radius: 12px; border: 1px solid rgba(0,255,255,0.08);")
        self._state = 'ACTIVE'

    def set_state(self, s: str) -> None:
        try:
            self._state = s
            # update visuals per state (placeholder)
            if s == 'LISTENING':
                self.setStyleSheet("background: rgba(0,50,60,0.4); border: 2px solid rgba(0,255,255,0.7);")
            elif s == 'SPEAKING':
                self.setStyleSheet("background: rgba(20,0,10,0.4); border: 2px solid rgba(0,200,255,0.9);")
            elif s == 'THINKING':
                self.setStyleSheet("background: rgba(5,5,20,0.4); border: 2px dashed rgba(120,120,255,0.6);")
            elif s == 'MUTED':
                self.setStyleSheet("background: rgba(40,40,40,0.4); border: 1px solid rgba(255,120,80,0.4);")
            else:
                self.setStyleSheet("background: rgba(10,10,15,0.3); border-radius: 12px; border: 1px solid rgba(0,255,255,0.08);")
        except Exception:
            logger.exception("Failed to set core state")

    def paintEvent(self, ev):
        try:
            p = QtGui.QPainter(self)
            p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            rect = self.rect()
            # draw reactor rings
            cx = rect.center().x()
            cy = rect.center().y()
            # simple gradient fill
            # Ensure QPointF is used for compatibility with PyQt6 which
            # requires floating point coordinates for gradient centers.
            center = QtCore.QPointF(rect.center())
            grad = QtGui.QRadialGradient(center, float(rect.width() / 2))
            grad.setColorAt(0.0, QtGui.QColor(0, 200, 255, 140))
            grad.setColorAt(1.0, QtGui.QColor(0, 0, 0, 20))
            p.setBrush(QtGui.QBrush(grad))
            # PenStyle enum may be nested differently across bindings
            p.setPen(getattr(QtCore.Qt, "PenStyle", QtCore.Qt).NoPen)
            p.drawEllipse(rect.adjusted(20,20,-20,-20))
            p.end()
        except Exception:
            logger.exception("CoreWidget paint failed")
