"""Background WiFi polling service."""

from __future__ import annotations

import threading
from datetime import datetime

from PySide6.QtCore import QObject, QTimer, Signal

from super_calender.services.wifi_service import WifiPollResult, process_wifi_poll


class WifiMonitor(QObject):
    """Poll WiFi in the background and emit UI-safe updates."""

    status_changed = Signal(object)
    attendance_changed = Signal()
    error = Signal(str)

    _poll_finished = Signal(object)
    _poll_failed = Signal(str)

    def __init__(self, interval_seconds: int = 60, parent: QObject | None = None):
        super().__init__(parent)
        self._interval_seconds = max(10, interval_seconds)
        self._last_poll_at: datetime | None = None
        self._poll_in_progress = False

        self._timer = QTimer(self)
        self._timer.setInterval(self._interval_seconds * 1000)
        self._timer.timeout.connect(lambda: self.poll_now(count_elapsed=True))

        self._poll_finished.connect(self._handle_poll_finished)
        self._poll_failed.connect(self._handle_poll_failed)

    def start(self) -> None:
        if self._timer.isActive():
            return
        self._last_poll_at = datetime.now()
        self._timer.start()
        self.poll_now(count_elapsed=False)

    def stop(self) -> None:
        self._timer.stop()

    def poll_now(self, count_elapsed: bool = False) -> None:
        if self._poll_in_progress:
            return

        now = datetime.now()
        elapsed_minutes = 0.0
        if count_elapsed and self._last_poll_at is not None:
            elapsed_seconds = max(0.0, (now - self._last_poll_at).total_seconds())
            elapsed_minutes = min(
                elapsed_seconds / 60.0,
                (self._interval_seconds * 2) / 60.0,
            )
        self._last_poll_at = now
        self._poll_in_progress = True

        worker = threading.Thread(
            target=self._run_poll,
            args=(elapsed_minutes,),
            daemon=True,
        )
        worker.start()

    def _run_poll(self, elapsed_minutes: float) -> None:
        try:
            self._poll_finished.emit(process_wifi_poll(elapsed_minutes))
        except Exception as exc:  # pragma: no cover - defensive background guard
            self._poll_failed.emit(str(exc))

    def _handle_poll_finished(self, result: WifiPollResult) -> None:
        self._poll_in_progress = False
        self.status_changed.emit(result)
        if result.attendance_changed:
            self.attendance_changed.emit()

    def _handle_poll_failed(self, message: str) -> None:
        self._poll_in_progress = False
        self.error.emit(message)
