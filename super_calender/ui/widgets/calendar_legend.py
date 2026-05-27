"""Dynamic legend widget showing leave types from DB + fixed items. White theme."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel

from super_calender.services.date_status import TYPE_COLORS
from super_calender.services.leave_service import get_all_leave_types
from super_calender.utils.i18n import I18n


class _ColorDot(QLabel):
    DOT_SIZE = 12

    def __init__(self, color_hex: str, parent=None):
        super().__init__(parent)
        self._color = QColor(color_hex)
        self.setFixedSize(self.DOT_SIZE, self.DOT_SIZE)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(self._color)
        painter.setPen(QColor("#DEE2E6"))
        painter.drawEllipse(1, 1, self.DOT_SIZE - 2, self.DOT_SIZE - 2)


class CalendarLegend(QWidget):
    """Horizontal legend bar: leave types + WIOE + public holiday + weekend."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        self._main_layout = QHBoxLayout(self)
        self._main_layout.setContentsMargins(8, 4, 8, 4)
        self._main_layout.setSpacing(14)
        self.refresh_labels()

    def refresh_labels(self) -> None:
        self._clear_items()
        self._main_layout.addStretch()

        for lt in get_all_leave_types():
            self._add_item(lt.color, lt.name)

        self._add_item(TYPE_COLORS["wio"], I18n.t("legend.wio"))
        self._add_item(TYPE_COLORS["wfh"], I18n.t("legend.wfh"))
        self._add_item(TYPE_COLORS["wioe"], I18n.t("legend.wioe"))
        self._add_item(TYPE_COLORS["public_holiday"], I18n.t("legend.public_holiday"))
        self._add_item(TYPE_COLORS["weekend"], I18n.t("legend.weekend"))

        self._main_layout.addStretch()

    def _add_item(self, color: str, text: str) -> None:
        dot = _ColorDot(color)
        label = QLabel(text)
        label.setStyleSheet("color: #495057; font-size: 12px;")

        item = QWidget()
        item_layout = QHBoxLayout(item)
        item_layout.setContentsMargins(0, 0, 0, 0)
        item_layout.setSpacing(4)
        item_layout.addWidget(dot)
        item_layout.addWidget(label)
        self._main_layout.insertWidget(self._main_layout.count() - 1, item)

    def _clear_items(self) -> None:
        while self._main_layout.count() > 0:
            item = self._main_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
