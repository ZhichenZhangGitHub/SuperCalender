"""Calendar page: custom month calendar with leave/attendance color coding + legend."""

from __future__ import annotations

from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
)
from PySide6.QtGui import QFont

from super_calender.utils.i18n import I18n
from super_calender.ui.widgets.leave_calendar import LeaveCalendarWidget
from super_calender.ui.widgets.calendar_legend import CalendarLegend


TOP_BAR_QSS = """
QPushButton#todayBtn {
    background-color: #0D6EFD;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 6px 16px;
    font-size: 13px;
}
QPushButton#todayBtn:hover {
    background-color: #0B5ED7;
}
QLabel#monthLabel {
    color: #212529;
    font-weight: bold;
}
"""


class CalendarPage(QWidget):
    """Calendar page showing leave/vacation/attendance calendar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._t = I18n.t

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        # ── Top bar: month nav + today button ──
        top_bar = self._create_top_bar()
        layout.addWidget(top_bar)

        # ── Calendar widget ──
        self.calendar = LeaveCalendarWidget()
        self.calendar.month_changed.connect(self._on_month_changed)
        layout.addWidget(self.calendar, 1)

        # ── Legend ──
        self.legend = CalendarLegend()
        layout.addWidget(self.legend)

        # Initial load
        self.calendar.refresh()
        self._on_month_changed(self.calendar.yearShown(), self.calendar.monthShown())

    def _create_top_bar(self) -> QWidget:
        bar = QWidget()
        bar.setStyleSheet(TOP_BAR_QSS)
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(0, 0, 0, 4)

        # Month label
        self.month_label = QLabel()
        self.month_label.setObjectName("monthLabel")
        month_font = QFont()
        month_font.setPointSize(16)
        self.month_label.setFont(month_font)
        bar_layout.addWidget(self.month_label)

        bar_layout.addStretch()

        # Today button
        today_btn = QPushButton(I18n.t("calendar.today"))
        today_btn.setObjectName("todayBtn")
        today_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        today_btn.clicked.connect(self._go_today)
        bar_layout.addWidget(today_btn)

        return bar

    def _on_month_changed(self, year: int, month: int) -> None:
        lang = I18n._lang
        if lang == "zh_CN":
            self.month_label.setText(f"{year}年 {month}月")
        else:
            from calendar import month_name
            self.month_label.setText(f"{month_name[month]} {year}")

    def _go_today(self) -> None:
        today = QDate.currentDate()
        self.calendar.setSelectedDate(today)
        self.calendar.showToday()
        self.calendar.refresh()
        self._on_month_changed(today.year(), today.month())

    def refresh(self) -> None:
        """Reload calendar data (called after data changes or language switch)."""
        self.calendar.refresh()
        self.legend.refresh_labels()
        self._on_month_changed(
            self.calendar.yearShown(), self.calendar.monthShown()
        )

    def on_language_changed(self, lang: str) -> None:
        """Called from MainWindow when language toggles."""
        self.calendar.set_language(lang)
        self.legend.refresh_labels()
        self._on_month_changed(
            self.calendar.yearShown(), self.calendar.monthShown()
        )
