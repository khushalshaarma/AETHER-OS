"""Waveform visualizer widget used for listening/speaking visualization.

This widget accepts amplitude updates via `set_level(float)` and renders
an animated waveform at up to 60 FPS using a QTimer.
"""
from __future__ import annotations

try:
    from PySide6 import QtWidgets, QtCore, QtGui
except Exception:
    from PyQt6 import QtWidgets, QtCore, QtGui  # type: ignore

import collections


class WaveformWidget(QtWidgets.QWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFixedHeight(80)
        self._buffer = collections.deque(maxlen=120)
        self._level = 0.0
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self.update)
        self._timer.start(16)  # ~60 FPS

    def set_level(self, level: float) -> None:
        """Set the current amplitude level (0.0 - 1.0)."""
        try:
            self._level = max(0.0, min(1.0, float(level)))
        except Exception:
            self._level = 0.0

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        w = self.width()
        h = self.height()
        p.fillRect(0, 0, w, h, QtGui.QColor(0, 0, 0, 0))

        # push current level into buffer
        self._buffer.append(self._level)

        pen = QtGui.QPen(QtGui.QColor(0, 200, 255, 200))
        pen.setWidth(2)
        p.setPen(pen)

        N = len(self._buffer)
        if N < 2:
            return

        step = max(1, w / (N - 1))
        for i, val in enumerate(self._buffer):
            x = int(i * step)
            amp = val * (h / 2)
            y1 = (h / 2) - amp
            y2 = (h / 2) + amp
            p.drawLine(x, y1, x, y2)

        p.end()
