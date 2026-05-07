"""System monitor panel: CPU, RAM, battery and running apps."""
from __future__ import annotations

try:
    from PySide6 import QtWidgets, QtCore
except Exception:
    from PyQt6 import QtWidgets, QtCore  # type: ignore

import logging

logger = logging.getLogger(__name__)

# psutil optional: attempt to import, otherwise degrade gracefully
try:
    import psutil  # type: ignore
except Exception:
    psutil = None
    logger.debug("psutil not available; system stats will be limited")


class SystemWidget(QtWidgets.QFrame):
    def __init__(self, orchestrator, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.orch = orchestrator
        self.setFixedSize(420, 200)
        self.setStyleSheet('background: rgba(5,5,10,0.4); border-radius: 8px;')
        self.layout = QtWidgets.QVBoxLayout(self)
        self.label = QtWidgets.QLabel('System Stats')
        self.layout.addWidget(self.label)
        self.cpu = QtWidgets.QLabel('CPU:')
        self.mem = QtWidgets.QLabel('RAM:')
        self.net = QtWidgets.QLabel('Net:')
        self.layout.addWidget(self.cpu)
        self.layout.addWidget(self.mem)
        self.layout.addWidget(self.net)

    def update_stats(self):
        try:
            if not psutil:
                self.cpu.setText('CPU: n/a')
                self.mem.setText('RAM: n/a')
                self.net.setText('Net: n/a')
                return

            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory().percent
            net = psutil.net_io_counters()
            self.cpu.setText(f'CPU: {cpu}%')
            self.mem.setText(f'RAM: {mem}%')
            self.net.setText(f'Net: sent={net.bytes_sent//1024}KB recv={net.bytes_recv//1024}KB')
        except Exception:
            logger.exception('Failed to update system stats')
