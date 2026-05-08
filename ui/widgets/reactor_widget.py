"""Advanced reactor widget (simplified): concentric rings and particles.

This implementation focuses on a performant QPainter-based animation
with adaptive frame skipping when idle.
"""
from __future__ import annotations

try:
    from PySide6 import QtWidgets, QtCore, QtGui
except Exception:
    from PyQt6 import QtWidgets, QtCore, QtGui  # type: ignore

import math
import random


class ReactorWidget(QtWidgets.QWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFixedSize(360, 360)
        self._t = 0.0
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)
        self._particles = [self._make_particle() for _ in range(40)]
        self._state = 'IDLE'

    def _make_particle(self):
        return {
            'angle': random.random() * 2 * math.pi,
            'radius': 60 + random.random() * 120,
            'speed': 0.002 + random.random() * 0.01,
            'size': 1 + random.random() * 3,
            'phase': random.random() * 2 * math.pi,
        }

    def _tick(self):
        self._t += 1
        # reduce update rate when idle
        if self._state == 'IDLE' and (self._t % 3) != 0:
            return
        for p in self._particles:
            p['angle'] += p['speed'] * (1.0 if self._state != 'IDLE' else 0.2)
        self.update()

    def set_state(self, s: str) -> None:
        self._state = (s or '').upper()

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        r = self.rect()
        cx = r.center().x()
        cy = r.center().y()

        # background glow
        # PyQt6 requires a QPointF for radial gradient centers and a float
        # for the radius. Convert as needed to avoid crashes between
        # PySide6 (which may accept QPoint) and PyQt6 which is strict.
        center = QtCore.QPointF(r.center())
        glow = QtGui.QRadialGradient(center, float(r.width() / 2))
        glow.setColorAt(0.0, QtGui.QColor(0, 160, 220, 40))
        glow.setColorAt(1.0, QtGui.QColor(0, 0, 0, 0))
        p.fillRect(r, QtGui.QBrush(glow))

        # rings
        for i in range(3):
            pen = QtGui.QPen(QtGui.QColor(0, 200 - i*40, 255, 120))
            pen.setWidth(2)
            p.setPen(pen)
            radius = 40 + i * 40 + (math.sin(self._t * 0.02 + i) * 6)
            p.drawEllipse(QtCore.QPoint(cx, cy), int(radius), int(radius))

        # particles
        for par in self._particles:
            ang = par['angle']
            rad = par['radius']
            x = cx + math.cos(ang) * rad
            y = cy + math.sin(ang) * rad
            alpha = 200 if self._state != 'IDLE' else 90
            color = QtGui.QColor(160, 255, 240, alpha)
            # PenStyle enum may be nested differently across bindings
            p.setPen(getattr(QtCore.Qt, "PenStyle", QtCore.Qt).NoPen)
            p.setBrush(color)
            size = par['size'] * (1.0 if self._state != 'IDLE' else 0.6)
            p.drawEllipse(QtCore.QPointF(x, y), size, size)

        p.end()
