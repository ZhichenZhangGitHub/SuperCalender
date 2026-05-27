"""WIO status card — three-color (green/yellow/red) compliance indicator."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel
from PySide6.QtGui import QFont

from super_calender.services.wio_engine import WioResult
from super_calender.utils.i18n import I18n

STATUS_STYLES = {
    "green":  ("#D4EDDA", "#155724", "wio.status_green"),
    "yellow": ("#FFF3CD", "#856404", "wio.status_yellow"),
    "red":    ("#F8D7DA", "#721C24", "wio.status_red"),
}


class WioStatusCard(QFrame):
    """Card showing WIO rate, days, and compliance status."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameStyle(QFrame.Shape.StyledPanel)
        self.setMinimumHeight(120)

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(20, 16, 20, 16)
        main_layout.setSpacing(24)

        # ── Left: Rate percentage ──
        left = QVBoxLayout()
        self.rate_label = QLabel("--%")
        rate_font = QFont()
        rate_font.setPointSize(36)
        rate_font.setBold(True)
        self.rate_label.setFont(rate_font)
        self.rate_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left.addWidget(self.rate_label)

        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status_font = QFont()
        status_font.setPointSize(13)
        self.status_label.setFont(status_font)
        left.addWidget(self.status_label)
        main_layout.addLayout(left)

        # ── Right: Details ──
        right = QVBoxLayout()
        right.setSpacing(6)

        self.days_label = QLabel("")
        days_font = QFont()
        days_font.setPointSize(14)
        self.days_label.setFont(days_font)
        right.addWidget(self.days_label)

        self.min_label = QLabel("")
        min_font = QFont()
        min_font.setPointSize(12)
        self.min_label.setFont(min_font)
        right.addWidget(self.min_label)

        self.target_label = QLabel("")
        target_font = QFont()
        target_font.setPointSize(12)
        self.target_label.setFont(target_font)
        right.addWidget(self.target_label)

        self.needed_label = QLabel("")
        needed_font = QFont()
        needed_font.setPointSize(12)
        self.needed_label.setFont(needed_font)
        right.addWidget(self.needed_label)

        right.addStretch()
        main_layout.addLayout(right, 1)

    def update_result(self, result: WioResult) -> None:
        t = I18n.t
        bg, fg, status_key = STATUS_STYLES[result.status]

        self.setStyleSheet(
            f"WioStatusCard {{ background-color: {bg}; border: 1px solid {fg}; "
            f"border-radius: 10px; }}"
            f"QLabel {{ color: {fg}; }}"
        )

        self.rate_label.setText(f"{result.rate:.0f}%")
        self.status_label.setText(t(status_key))

        self.days_label.setText(
            t("wio.days_detail", actual=self._format_days(result.actual_days),
              base=self._format_days(result.base_days), period="")
        )

        self.min_label.setText(
            t("wio.min_detail", min=self._format_days(result.min_required))
        )
        self.target_label.setText(
            t("wio.target_detail", rate=self._format_days(result.target_rate))
        )

        if result.status == "green":
            self.needed_label.setText(t("wio.compliant_msg"))
        else:
            self.needed_label.setText(
                t("wio.needed_detail",
                  needed=self._format_days(result.remaining_needed),
                  remaining=self._format_days(result.remaining_workdays))
            )

    @staticmethod
    def _format_days(value: float) -> str:
        return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"
