"""General application settings page."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QRectF
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from super_calender.services.startup_service import (
    is_startup_enabled,
    is_startup_supported,
    set_startup_enabled,
)
from super_calender.utils.i18n import I18n


PAGE_QSS = """
QWidget {
    background-color: #FFFFFF;
}
QScrollArea {
    border: none;
    background: transparent;
}
QFrame#section {
    background-color: #FFFFFF;
    border: 1px solid #DEE2E6;
    border-radius: 8px;
}
QFrame#settingRow {
    background-color: #F8F9FA;
    border: 1px solid #E9ECEF;
    border-radius: 8px;
}
QLabel#optionLabel {
    color: #212529;
    font-size: 14px;
    font-weight: bold;
}
QLabel#statusLabel {
    font-size: 12px;
    font-weight: bold;
}
QLabel#hint {
    color: #6C757D;
    font-size: 12px;
}
QPushButton {
    background-color: #E9ECEF;
    color: #212529;
    border: none;
    border-radius: 6px;
    padding: 7px 14px;
    font-size: 13px;
}
QPushButton:hover {
    background-color: #DEE2E6;
}
"""


class _Switch(QAbstractButton):
    """Compact painted toggle for binary app settings."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(50, 28)
        self.toggled.connect(lambda _checked: self.update())

    def sizeHint(self) -> QSize:
        return QSize(50, 28)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        if not self.isEnabled():
            track_color = QColor("#E9ECEF")
            knob_color = QColor("#ADB5BD")
        elif self.isChecked():
            track_color = QColor("#198754")
            knob_color = QColor("#FFFFFF")
        else:
            track_color = QColor("#CED4DA")
            knob_color = QColor("#FFFFFF")

        width = self.width()
        height = self.height()
        painter.setBrush(track_color)
        painter.drawRoundedRect(QRectF(0, 0, width, height), height / 2, height / 2)

        margin = 3
        diameter = height - margin * 2
        x = width - diameter - margin if self.isChecked() else margin
        painter.setBrush(knob_color)
        painter.drawEllipse(QRectF(x, margin, diameter, diameter))


class GeneralSettingsPage(QWidget):
    """Application-level settings such as startup behavior."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._t = I18n.t
        self._loading = False
        self.setStyleSheet(PAGE_QSS)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        self.title_label = QLabel()
        self.title_label.setStyleSheet("color: #212529; font-size: 18px; font-weight: bold;")
        layout.addWidget(self.title_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(12)
        content_layout.addWidget(self._create_startup_section())
        content_layout.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

    def _create_startup_section(self) -> QFrame:
        section = QFrame()
        section.setObjectName("section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(10)

        header = QHBoxLayout()
        self.startup_title_label = QLabel()
        self.startup_title_label.setStyleSheet("color: #212529; font-size: 16px; font-weight: bold;")
        header.addWidget(self.startup_title_label)
        header.addStretch()
        layout.addLayout(header)

        row = QFrame()
        row.setObjectName("settingRow")
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(12, 10, 12, 10)
        row_layout.setSpacing(12)

        self.startup_switch = _Switch()
        self.startup_switch.toggled.connect(self._toggle_startup)
        row_layout.addWidget(self.startup_switch)

        label_layout = QVBoxLayout()
        label_layout.setContentsMargins(0, 0, 0, 0)
        label_layout.setSpacing(3)
        self.startup_option_label = QLabel()
        self.startup_option_label.setObjectName("optionLabel")
        label_layout.addWidget(self.startup_option_label)

        self.startup_status_label = QLabel()
        self.startup_status_label.setObjectName("statusLabel")
        label_layout.addWidget(self.startup_status_label)
        row_layout.addLayout(label_layout, 1)
        layout.addWidget(row)

        self.startup_hint_label = QLabel()
        self.startup_hint_label.setObjectName("hint")
        self.startup_hint_label.setWordWrap(True)
        layout.addWidget(self.startup_hint_label)

        self.refresh_btn = QPushButton()
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self.refresh)
        layout.addWidget(self.refresh_btn, 0, Qt.AlignmentFlag.AlignLeft)

        return section

    def refresh(self) -> None:
        self._set_texts()
        supported = is_startup_supported()
        self._loading = True
        self.startup_switch.setEnabled(supported)
        self.startup_switch.setChecked(is_startup_enabled() if supported else False)
        self._loading = False
        self._update_startup_status()

    def on_language_changed(self, lang: str) -> None:
        self._t = I18n.t
        self._set_texts()

    def _set_texts(self) -> None:
        self.title_label.setText(self._t("general.title"))
        self.startup_title_label.setText(self._t("general.startup_section"))
        self.startup_option_label.setText(self._t("general.startup_enabled"))
        self.refresh_btn.setText(self._t("general.refresh_status"))
        hint = self._t("general.startup_hint")
        if not is_startup_supported():
            hint = self._t("general.startup_unsupported")
        self.startup_hint_label.setText(hint)
        self._update_startup_status()

    def _toggle_startup(self, enabled: bool) -> None:
        if self._loading:
            return
        try:
            set_startup_enabled(enabled)
        except Exception as exc:
            self._loading = True
            self.startup_switch.setChecked(not enabled)
            self._loading = False
            self._update_startup_status()
            self._show_message(
                QMessageBox.Icon.Warning,
                self._t("common.error"),
                self._t("general.startup_failed", error=str(exc)),
            )
            return
        self._show_message(
            QMessageBox.Icon.Information,
            self._t("general.title"),
            self._t("general.startup_saved"),
        )
        self._update_startup_status()

    def _update_startup_status(self) -> None:
        if not hasattr(self, "startup_status_label"):
            return
        enabled = self.startup_switch.isChecked()
        if not self.startup_switch.isEnabled():
            self.startup_status_label.setText(self._t("general.startup_off"))
            self.startup_status_label.setStyleSheet("color: #ADB5BD;")
            return
        self.startup_status_label.setText(
            self._t("general.startup_on" if enabled else "general.startup_off")
        )
        color = "#198754" if enabled else "#6C757D"
        self.startup_status_label.setStyleSheet(f"color: {color};")

    def _show_message(self, icon: QMessageBox.Icon, title: str, text: str) -> None:
        box = QMessageBox(self)
        box.setIcon(icon)
        box.setWindowTitle(title)
        box.setText(text)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setStyleSheet(
            "QMessageBox { background-color: #FFFFFF; }"
            "QMessageBox QLabel { color: #212529; background: transparent; font-size: 13px; }"
            "QMessageBox QPushButton {"
            "background-color: #E9ECEF; color: #212529; border: 1px solid #CED4DA;"
            "border-radius: 6px; padding: 6px 14px; min-width: 72px;"
            "}"
            "QMessageBox QPushButton:hover { background-color: #DEE2E6; }"
        )
        box.exec()
