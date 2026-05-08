"""Animation helpers for UI (particles, waveform and core animations).

This module contains lightweight animation classes using Qt's animation
framework to produce cinematic effects. Heavy OpenGL features may be
added later; keep CPU/GL usage optional.
"""
from __future__ import annotations

try:
    from PySide6 import QtCore, QtGui, QtWidgets
except Exception:
    from PyQt6 import QtCore, QtGui, QtWidgets  # type: ignore

import math
import logging

logger = logging.getLogger(__name__)


class BreathingAnimation(QtCore.QObject):
    def __init__(self, widget: QtWidgets.QWidget, min_opacity: float = 0.4, max_opacity: float = 0.9, duration: int = 3000):
        super().__init__()
        self.widget = widget
        self.anim = QtCore.QPropertyAnimation(widget, b"windowOpacity")
        self.anim.setDuration(duration)
        self.anim.setStartValue(min_opacity)
        self.anim.setEndValue(max_opacity)
        self.anim.setLoopCount(-1)
        # QEasingCurve enum location can differ between PySide6 and PyQt6.
        # Build a QEasingCurve object and set its type in a robust way so
        # this works regardless of whether the enum is exposed at the
        # class level or under QEasingCurve.Type.
        try:
            curve = QtCore.QEasingCurve()
            etype = getattr(QtCore.QEasingCurve, "InOutSine", None)
            if etype is None and hasattr(QtCore.QEasingCurve, "Type"):
                etype = getattr(QtCore.QEasingCurve.Type, "InOutSine", None)
            if etype is not None:
                try:
                    curve.setType(etype)
                except Exception:
                    # fallback: construct with the enum value
                    try:
                        curve = QtCore.QEasingCurve(etype)
                    except Exception:
                        pass
            self.anim.setEasingCurve(curve)
        except Exception:
            # If any of the above fails, fall back silently to defaults
            pass
        self.anim.start()


class PulseAnimator(QtCore.QObject):
    def __init__(self, widget: QtWidgets.QWidget, prop: bytes = b"geometry", duration: int = 600):
        super().__init__()
        self.widget = widget
        self.anim = QtCore.QPropertyAnimation(widget, prop)
        self.anim.setDuration(duration)
        self.anim.setLoopCount(-1)
        # Same enum compatibility handling as above for InOutQuad.
        try:
            curve = QtCore.QEasingCurve()
            etype = getattr(QtCore.QEasingCurve, "InOutQuad", None)
            if etype is None and hasattr(QtCore.QEasingCurve, "Type"):
                etype = getattr(QtCore.QEasingCurve.Type, "InOutQuad", None)
            if etype is not None:
                try:
                    curve.setType(etype)
                except Exception:
                    try:
                        curve = QtCore.QEasingCurve(etype)
                    except Exception:
                        pass
            self.anim.setEasingCurve(curve)
        except Exception:
            pass
        # caller must configure start/end geometry
