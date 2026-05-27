"""WIO compliance statistics page."""

from __future__ import annotations

from datetime import date, timedelta
import calendar as cal_mod

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QButtonGroup, QDoubleSpinBox,
)

from super_calender.services.wio_engine import (
    calculate_wio, get_daily_statuses,
    get_wio_target_rate, set_wio_target_rate,
)
from super_calender.ui.widgets.wio_status_card import WioStatusCard
from super_calender.ui.widgets.wio_chart import WioChart
from super_calender.utils.i18n import I18n


PAGE_QSS = """
QTableWidget {
    background-color: #FFFFFF;
    color: #212529;
    border: 1px solid #DEE2E6;
    border-radius: 8px;
    gridline-color: #DEE2E6;
    font-size: 13px;
}
QTableWidget::item { padding: 6px 8px; }
QHeaderView::section {
    background-color: #F8F9FA;
    color: #495057;
    border: none;
    border-bottom: 2px solid #DEE2E6;
    padding: 8px;
    font-weight: bold;
    font-size: 12px;
}
QPushButton#periodBtn {
    background-color: #E9ECEF;
    color: #212529;
    border: none;
    border-radius: 6px;
    padding: 6px 16px;
    font-size: 13px;
}
QPushButton#periodBtn:hover { background-color: #DEE2E6; }
QPushButton#periodBtn:checked {
    background-color: #0D6EFD;
    color: #FFFFFF;
    font-weight: bold;
}
QPushButton#rateStepBtn {
    background-color: #F8F9FA;
    color: #212529;
    border: 1px solid #DEE2E6;
    border-radius: 6px;
    padding: 0;
    font-size: 16px;
    font-weight: bold;
}
QPushButton#rateStepBtn:hover { background-color: #E9ECEF; }
QDoubleSpinBox#rateSpin {
    background-color: #FFFFFF;
    color: #212529;
    border: 1px solid #DEE2E6;
    border-radius: 6px;
    padding: 4px 8px;
    font-size: 13px;
    selection-background-color: #0D6EFD;
    selection-color: #FFFFFF;
}
"""

STATUS_COLORS = {
    "wio":            "#D4EDDA",
    "wfh":            "#E2E3BD",
    "leave":          "#FFF3CD",
    "wioe":           "#D1ECF1",
    "public_holiday": "#E8DAEF",
    "weekend":        "#E9ECEF",
    "workday":        "#FFFFFF",
    "absent":         "#F8D7DA",
}


class WioPage(QWidget):
    """WIO statistics page with period selector, status card, chart, and daily table."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._t = I18n.t
        self.setStyleSheet(PAGE_QSS)

        self._current_period = "monthly"
        self._current_start, self._current_end = self._this_month()
        self._periods = ["weekly", "monthly", "yearly"]

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        # ── Period selector ──
        period_bar = QHBoxLayout()
        self._period_label = QLabel(self._t("wio.period_label") + ":")
        self._period_label.setStyleSheet("color: #212529; font-size: 14px; font-weight: bold;")
        period_bar.addWidget(self._period_label)

        self._period_group = QButtonGroup(self)
        self._period_group.setExclusive(True)
        self._period_buttons: list[QPushButton] = []
        for pid, key in enumerate(["wio.period_week", "wio.period_month", "wio.period_year"]):
            btn = QPushButton(self._t(key))
            btn.setObjectName("periodBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, p=pid: self._on_period(p))
            self._period_group.addButton(btn, pid)
            self._period_buttons.append(btn)
            period_bar.addWidget(btn)
        period_bar.addStretch()

        self._refresh_btn = QPushButton(self._t("wio.refresh"))
        self._refresh_btn.setObjectName("periodBtn")
        self._refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._refresh_btn.clicked.connect(self.refresh)
        period_bar.addWidget(self._refresh_btn)
        layout.addLayout(period_bar)

        # ── Target rate + period navigation ──
        target_bar = QHBoxLayout()
        self._target_label = QLabel(self._t("wio.target_rate_label") + ":")
        self._target_label.setStyleSheet("color: #212529; font-size: 13px; font-weight: bold;")
        target_bar.addWidget(self._target_label)

        minus_btn = QPushButton("-")
        minus_btn.setObjectName("rateStepBtn")
        minus_btn.setFixedSize(34, 30)
        minus_btn.setAutoRepeat(True)
        minus_btn.clicked.connect(lambda: self._step_target_rate(-1))
        target_bar.addWidget(minus_btn)

        self._target_rate_spin = QDoubleSpinBox()
        self._target_rate_spin.setObjectName("rateSpin")
        self._target_rate_spin.setRange(0, 100)
        self._target_rate_spin.setDecimals(0)
        self._target_rate_spin.setSingleStep(1)
        self._target_rate_spin.setSuffix("%")
        self._target_rate_spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        self._target_rate_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._target_rate_spin.setFixedWidth(92)
        self._target_rate_spin.lineEdit().setStyleSheet("color: #212529; background: transparent;")
        self._target_rate_spin.valueChanged.connect(self._on_target_rate_changed)
        target_bar.addWidget(self._target_rate_spin)

        plus_btn = QPushButton("+")
        plus_btn.setObjectName("rateStepBtn")
        plus_btn.setFixedSize(34, 30)
        plus_btn.setAutoRepeat(True)
        plus_btn.clicked.connect(lambda: self._step_target_rate(1))
        target_bar.addWidget(plus_btn)

        self._range_label = QLabel()
        self._range_label.setStyleSheet("color: #6C757D; font-size: 12px;")
        target_bar.addWidget(self._range_label)
        target_bar.addStretch()

        self._prev_period_btn = QPushButton(self._t("wio.prev_period"))
        self._prev_period_btn.setObjectName("periodBtn")
        self._prev_period_btn.clicked.connect(self._go_prev_period)
        target_bar.addWidget(self._prev_period_btn)

        self._current_period_btn = QPushButton(self._t("wio.current_period"))
        self._current_period_btn.setObjectName("periodBtn")
        self._current_period_btn.clicked.connect(self._go_current_period)
        target_bar.addWidget(self._current_period_btn)

        self._next_period_btn = QPushButton(self._t("wio.next_period"))
        self._next_period_btn.setObjectName("periodBtn")
        self._next_period_btn.clicked.connect(self._go_next_period)
        target_bar.addWidget(self._next_period_btn)

        layout.addLayout(target_bar)

        # ── Status card ──
        self._status_card = WioStatusCard()
        layout.addWidget(self._status_card)

        # ── Trend chart ──
        self._chart = WioChart()
        layout.addWidget(self._chart, 0)

        # ── Daily detail table ──
        self._detail_label = QLabel(self._t("wio.daily_title"))
        self._detail_label.setStyleSheet("color: #212529; font-size: 14px; font-weight: bold;")
        layout.addWidget(self._detail_label)

        self._table = QTableWidget()
        self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels([
            self._t("wio.col_date"),
            self._t("wio.col_status"),
            self._t("wio.col_label"),
            self._t("wio.col_note"),
        ])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.setMinimumHeight(260)
        layout.addWidget(self._table, 1)

        # Default: select "month"
        self._period_group.button(1).setChecked(True)
        self.refresh()

    def _on_period(self, pid: int) -> None:
        today = date.today()
        self._current_period = self._periods[pid]
        if self._current_period == "weekly":
            start = today - timedelta(days=today.weekday())
            self._current_start = start
            self._current_end = start + timedelta(days=6)
        elif self._current_period == "monthly":
            self._current_start, self._current_end = self._this_month()
        else:
            self._current_start = date(today.year, 1, 1)
            self._current_end = date(today.year, 12, 31)
        self.refresh()

    def _this_month(self) -> tuple[date, date]:
        today = date.today()
        last_day = cal_mod.monthrange(today.year, today.month)[1]
        return date(today.year, today.month, 1), date(today.year, today.month, last_day)

    def _go_prev_period(self) -> None:
        self._shift_period(-1)
        self.refresh()

    def _go_current_period(self) -> None:
        index = self._periods.index(self._current_period)
        self._on_period(index)

    def _go_next_period(self) -> None:
        self._shift_period(1)
        self.refresh()

    def _shift_period(self, direction: int) -> None:
        if self._current_period == "weekly":
            delta = timedelta(days=7 * direction)
            self._current_start += delta
            self._current_end += delta
        elif self._current_period == "monthly":
            year = self._current_start.year
            month = self._current_start.month + direction
            while month < 1:
                year -= 1
                month += 12
            while month > 12:
                year += 1
                month -= 12
            last_day = cal_mod.monthrange(year, month)[1]
            self._current_start = date(year, month, 1)
            self._current_end = date(year, month, last_day)
        else:
            year = self._current_start.year + direction
            self._current_start = date(year, 1, 1)
            self._current_end = date(year, 12, 31)

    def _step_target_rate(self, delta: float) -> None:
        value = max(0, min(100, self._target_rate_spin.value() + delta))
        self._target_rate_spin.setValue(value)

    def _on_target_rate_changed(self, value: float) -> None:
        set_wio_target_rate(self._current_period, value, self._current_start)
        self.refresh()

    def _sync_period_controls(self) -> None:
        rate = get_wio_target_rate(self._current_period, self._current_start)
        self._target_rate_spin.blockSignals(True)
        self._target_rate_spin.setValue(rate)
        self._target_rate_spin.blockSignals(False)

        self._prev_period_btn.setText(self._t(f"wio.prev_{self._current_period}"))
        self._current_period_btn.setText(self._t(f"wio.current_{self._current_period}"))
        self._next_period_btn.setText(self._t(f"wio.next_{self._current_period}"))
        self._range_label.setText(
            self._t(
                "wio.period_range",
                start=self._current_start.isoformat(),
                end=self._current_end.isoformat(),
            )
        )

    def refresh(self) -> None:
        self._sync_period_controls()

        # Status card
        result = calculate_wio(self._current_start, self._current_end, self._current_period)
        self._status_card.update_result(result)

        # Chart
        self._chart.update_data(self._current_start.year)

        # Daily table
        statuses = get_daily_statuses(self._current_start, self._current_end)
        self._table.setRowCount(len(statuses))
        for i, ds in enumerate(statuses):
            self._table.setItem(i, 0, QTableWidgetItem(ds.date.isoformat()))
            self._table.setItem(i, 1, QTableWidgetItem(ds.status))

            label_item = QTableWidgetItem(ds.label)
            label_item.setBackground(QColor(STATUS_COLORS.get(ds.status, "#FFFFFF")))
            self._table.setItem(i, 2, label_item)

            self._table.setItem(i, 3, QTableWidgetItem(ds.note))

    def on_language_changed(self, lang: str) -> None:
        for btn, key in zip(
            self._period_buttons,
            ["wio.period_week", "wio.period_month", "wio.period_year"],
        ):
            btn.setText(self._t(key))
        self._period_label.setText(self._t("wio.period_label") + ":")
        self._refresh_btn.setText(self._t("wio.refresh"))
        self._target_label.setText(self._t("wio.target_rate_label") + ":")
        self._prev_period_btn.setText(self._t(f"wio.prev_{self._current_period}"))
        self._current_period_btn.setText(self._t(f"wio.current_{self._current_period}"))
        self._next_period_btn.setText(self._t(f"wio.next_{self._current_period}"))
        self._detail_label.setText(self._t("wio.daily_title"))
        self._chart.refresh_labels()
        self._table.setHorizontalHeaderLabels([
            self._t("wio.col_date"),
            self._t("wio.col_status"),
            self._t("wio.col_label"),
            self._t("wio.col_note"),
        ])
        self.refresh()
