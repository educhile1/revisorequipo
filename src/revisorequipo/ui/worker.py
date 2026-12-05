"""Hilo de trabajo QThread para ejecutar el triaje sin bloquear la interfaz."""

from __future__ import annotations

import threading
from datetime import datetime

from PySide6.QtCore import QThread, Signal

from revisorequipo.engine import TriageEngine


class TriageWorker(QThread):
    """Ejecuta TriageEngine en segundo plano emitiendo progreso y resultado."""

    progress = Signal(int, str)
    finished_result = Signal(object)
    failed = Signal(str)

    def __init__(self, since_dt: datetime, parent=None) -> None:
        super().__init__(parent)
        self.since_dt = since_dt
        self.cancel_event = threading.Event()
        self._engine = TriageEngine()

    def cancel(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:
        try:
            result = self._engine.run(
                since_dt=self.since_dt,
                cancel_event=self.cancel_event,
                progress_cb=lambda pct, msg: self.progress.emit(pct, msg),
            )
            self.finished_result.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))
