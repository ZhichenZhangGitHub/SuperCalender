"""Automatic check-in settings page."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QPushButton,
    QLabel,
    QFrame,
    QComboBox,
    QLineEdit,
    QDoubleSpinBox,
    QMessageBox,
    QScrollArea,
    QSizePolicy,
)

from super_calender.services.wifi_service import (
    MATCH_MODES,
    get_current_ssid,
    get_daily_hours_threshold,
    load_wifi_rules,
    match_wifi_rule,
    save_wifi_rules,
    set_daily_hours_threshold,
    validate_wifi_rule,
)
from super_calender.utils.config import AppConfig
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
QFrame#wifiRuleRow {
    background-color: #F8F9FA;
    border: 1px solid #DEE2E6;
    border-radius: 8px;
}
QLabel#fieldLabel {
    color: #6C757D;
    font-size: 12px;
    font-weight: bold;
}
QLabel#resultPill {
    background-color: #FFFFFF;
    border: 1px solid #DEE2E6;
    border-radius: 6px;
    color: #6C757D;
    font-size: 12px;
    font-weight: bold;
    padding: 5px 8px;
}
QLineEdit, QComboBox, QDoubleSpinBox {
    background-color: #FFFFFF;
    color: #212529;
    border: 1px solid #CED4DA;
    border-radius: 6px;
    padding: 5px 8px;
    font-size: 13px;
    min-height: 24px;
}
QLineEdit:hover, QComboBox:hover, QDoubleSpinBox:hover {
    border-color: #ADB5BD;
}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {
    border-color: #0D6EFD;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #212529;
    selection-background-color: #E9ECEF;
    border: 1px solid #DEE2E6;
}
QPushButton {
    background-color: #E9ECEF;
    color: #212529;
    border: none;
    border-radius: 6px;
    padding: 7px 14px;
    font-size: 13px;
    min-height: 18px;
}
QPushButton:hover {
    background-color: #DEE2E6;
}
QPushButton#primaryBtn {
    background-color: #0D6EFD;
    color: #FFFFFF;
    font-weight: bold;
}
QPushButton#primaryBtn:hover {
    background-color: #0B5ED7;
}
QPushButton#dangerBtn {
    background-color: #DC3545;
    color: #FFFFFF;
    font-weight: bold;
}
QPushButton#dangerBtn:hover {
    background-color: #C82333;
}
QPushButton#stepBtn {
    background-color: #FFFFFF;
    color: #212529;
    border: 1px solid #DEE2E6;
    border-radius: 6px;
    padding: 0;
    font-size: 16px;
    font-weight: bold;
}
QPushButton#stepBtn:hover {
    background-color: #E9ECEF;
}
"""


class _WifiRuleRow(QFrame):
    test_requested = Signal(object)
    delete_requested = Signal(object)

    def __init__(self, rule: dict[str, str] | None = None, parent=None):
        super().__init__(parent)
        self._t = I18n.t
        self._result_text = "settings.not_tested"
        self._result_color = "#6C757D"
        self.setObjectName("wifiRuleRow")
        self.setMinimumHeight(86)

        layout = QGridLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setHorizontalSpacing(10)
        layout.setVerticalSpacing(6)
        layout.setColumnStretch(1, 2)
        layout.setColumnStretch(2, 2)

        self.mode_label = QLabel()
        self.mode_label.setObjectName("fieldLabel")
        layout.addWidget(self.mode_label, 0, 0)

        self.pattern_label = QLabel()
        self.pattern_label.setObjectName("fieldLabel")
        layout.addWidget(self.pattern_label, 0, 1)

        self.description_label = QLabel()
        self.description_label.setObjectName("fieldLabel")
        layout.addWidget(self.description_label, 0, 2)

        self.result_label_title = QLabel()
        self.result_label_title.setObjectName("fieldLabel")
        layout.addWidget(self.result_label_title, 0, 3)

        self.mode_combo = QComboBox()
        self.mode_combo.setMinimumWidth(116)
        self.mode_combo.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.mode_combo, 1, 0)

        self.pattern_edit = QLineEdit()
        self.pattern_edit.setMinimumWidth(220)
        self.pattern_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.pattern_edit, 1, 1)

        self.description_edit = QLineEdit()
        self.description_edit.setMinimumWidth(180)
        self.description_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.description_edit, 1, 2)

        self.result_label = QLabel()
        self.result_label.setObjectName("resultPill")
        self.result_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.result_label.setMinimumWidth(92)
        layout.addWidget(self.result_label, 1, 3)

        action_widget = QWidget()
        action_layout = QHBoxLayout(action_widget)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(6)

        self.test_btn = QPushButton()
        self.test_btn.setFixedWidth(68)
        self.test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_btn.clicked.connect(lambda: self.test_requested.emit(self))
        action_layout.addWidget(self.test_btn)

        self.delete_btn = QPushButton()
        self.delete_btn.setObjectName("dangerBtn")
        self.delete_btn.setFixedWidth(68)
        self.delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_btn.clicked.connect(lambda: self.delete_requested.emit(self))
        action_layout.addWidget(self.delete_btn)
        layout.addWidget(action_widget, 1, 4)

        self.set_texts()
        if rule:
            self.set_rule(rule)

    def set_texts(self) -> None:
        self._t = I18n.t
        selected = self.mode_combo.currentData() or "contains"
        self.mode_combo.clear()
        for mode in MATCH_MODES:
            self.mode_combo.addItem(self._t(f"wifi.match.{mode}"), mode)
        index = self.mode_combo.findData(selected)
        self.mode_combo.setCurrentIndex(index if index >= 0 else self.mode_combo.findData("contains"))

        self.mode_label.setText(self._t("settings.col_mode"))
        self.pattern_label.setText(self._t("settings.col_pattern"))
        self.description_label.setText(self._t("settings.col_description"))
        self.result_label_title.setText(self._t("settings.col_result"))
        self.pattern_edit.setPlaceholderText(self._t("settings.pattern_placeholder"))
        self.description_edit.setPlaceholderText(self._t("settings.description_placeholder"))
        self.test_btn.setText(self._t("settings.test_rule"))
        self.delete_btn.setText(self._t("common.delete"))
        self.set_result(self._result_text, self._result_color)

    def set_rule(self, rule: dict[str, str]) -> None:
        index = self.mode_combo.findData(rule.get("match_mode", "contains"))
        self.mode_combo.setCurrentIndex(index if index >= 0 else self.mode_combo.findData("contains"))
        self.pattern_edit.setText(rule.get("pattern", ""))
        self.description_edit.setText(rule.get("description", ""))

    def rule(self) -> dict[str, str]:
        return {
            "match_mode": self.mode_combo.currentData() or "contains",
            "pattern": self.pattern_edit.text().strip(),
            "description": self.description_edit.text().strip(),
        }

    def has_text(self) -> bool:
        rule = self.rule()
        return bool(rule["pattern"] or rule["description"])

    def set_result(self, translation_key: str, color: str) -> None:
        self._result_text = translation_key
        self._result_color = color
        self.result_label.setText(self._t(translation_key))
        self.result_label.setStyleSheet(
            "QLabel#resultPill {"
            "background-color: #FFFFFF;"
            "border: 1px solid #DEE2E6;"
            "border-radius: 6px;"
            f"color: {color};"
            "font-size: 12px;"
            "font-weight: bold;"
            "padding: 5px 8px;"
            "}"
        )


class AutoCheckinPage(QWidget):
    """WiFi automatic check-in page with editable rules and threshold."""

    settings_changed = Signal()

    def __init__(self, config: AppConfig | None = None, parent=None):
        super().__init__(parent)
        self._t = I18n.t
        self._config = config
        self._current_ssid: str | None = None
        self._rule_rows: list[_WifiRuleRow] = []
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
        content_layout.addWidget(self._create_wifi_section())
        content_layout.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

    def _create_wifi_section(self) -> QFrame:
        section = QFrame()
        section.setObjectName("section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(14)

        header = QHBoxLayout()
        self.wifi_title_label = QLabel()
        self.wifi_title_label.setStyleSheet("color: #212529; font-size: 16px; font-weight: bold;")
        header.addWidget(self.wifi_title_label)
        header.addStretch()

        self.add_rule_btn = QPushButton()
        self.add_rule_btn.setObjectName("primaryBtn")
        self.add_rule_btn.setMinimumWidth(104)
        self.add_rule_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_rule_btn.clicked.connect(lambda: self._add_rule_row())
        header.addWidget(self.add_rule_btn)

        self.test_all_btn = QPushButton()
        self.test_all_btn.setMinimumWidth(92)
        self.test_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_all_btn.clicked.connect(self._test_all_rules)
        header.addWidget(self.test_all_btn)

        self.save_btn = QPushButton()
        self.save_btn.setObjectName("primaryBtn")
        self.save_btn.setMinimumWidth(82)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._save)
        header.addWidget(self.save_btn)
        layout.addLayout(header)

        status_row = QHBoxLayout()
        self.current_wifi_label = QLabel()
        self.current_wifi_label.setStyleSheet("color: #495057; font-size: 13px;")
        status_row.addWidget(self.current_wifi_label, 1)

        self.refresh_wifi_btn = QPushButton()
        self.refresh_wifi_btn.setMinimumWidth(104)
        self.refresh_wifi_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_wifi_btn.clicked.connect(self._refresh_current_wifi)
        status_row.addWidget(self.refresh_wifi_btn)
        layout.addLayout(status_row)

        threshold_row = QHBoxLayout()
        self.threshold_label = QLabel()
        self.threshold_label.setMinimumWidth(150)
        self.threshold_label.setStyleSheet("color: #212529; font-size: 13px; font-weight: bold;")
        threshold_row.addWidget(self.threshold_label)

        minus_btn = QPushButton("-")
        minus_btn.setObjectName("stepBtn")
        minus_btn.setFixedSize(34, 32)
        minus_btn.setAutoRepeat(True)
        minus_btn.clicked.connect(lambda: self._step_threshold(-0.5))
        threshold_row.addWidget(minus_btn)

        self.threshold_spin = QDoubleSpinBox()
        self.threshold_spin.setRange(0, 24)
        self.threshold_spin.setDecimals(1)
        self.threshold_spin.setSingleStep(0.5)
        self.threshold_spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        self.threshold_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.threshold_spin.setFixedWidth(116)
        threshold_row.addWidget(self.threshold_spin)

        plus_btn = QPushButton("+")
        plus_btn.setObjectName("stepBtn")
        plus_btn.setFixedSize(34, 32)
        plus_btn.setAutoRepeat(True)
        plus_btn.clicked.connect(lambda: self._step_threshold(0.5))
        threshold_row.addWidget(plus_btn)
        threshold_row.addStretch()
        layout.addLayout(threshold_row)

        self.rules_scroll = QScrollArea()
        self.rules_scroll.setWidgetResizable(True)
        self.rules_scroll.setMinimumHeight(300)
        self.rules_scroll.setMaximumHeight(420)
        self.rules_container = QWidget()
        self.rules_layout = QVBoxLayout(self.rules_container)
        self.rules_layout.setContentsMargins(0, 0, 0, 0)
        self.rules_layout.setSpacing(8)
        self.rules_layout.addStretch()
        self.rules_scroll.setWidget(self.rules_container)
        layout.addWidget(self.rules_scroll)

        return section

    def refresh(self) -> None:
        self._set_texts()
        self.threshold_spin.setValue(get_daily_hours_threshold(self._config))
        self._clear_rule_rows()
        rules = load_wifi_rules(self._config)
        if rules:
            for rule in rules:
                self._add_rule_row(rule)
        else:
            self._add_rule_row({"match_mode": "contains", "pattern": "", "description": ""})
        self._refresh_current_wifi(show_message=False)

    def on_language_changed(self, lang: str) -> None:
        self._t = I18n.t
        self._set_texts()
        for row in self._rule_rows:
            row.set_texts()
        self._update_current_wifi_label()

    def _set_texts(self) -> None:
        self.title_label.setText(self._t("settings.title"))
        self.wifi_title_label.setText(self._t("settings.wifi_section"))
        self.add_rule_btn.setText("+ " + self._t("settings.add_rule"))
        self.test_all_btn.setText(self._t("settings.test_all"))
        self.save_btn.setText(self._t("common.save"))
        self.refresh_wifi_btn.setText(self._t("settings.refresh_wifi"))
        self.threshold_label.setText(self._t("settings.daily_threshold") + ":")
        self.threshold_spin.setSuffix(" " + self._t("settings.hours_unit"))

    def _add_rule_row(self, rule: dict[str, str] | None = None) -> None:
        row = _WifiRuleRow(rule)
        row.test_requested.connect(self._test_rule_row)
        row.delete_requested.connect(self._delete_rule_row)
        self._rule_rows.append(row)
        self.rules_layout.insertWidget(self.rules_layout.count() - 1, row)

    def _delete_rule_row(self, row: _WifiRuleRow) -> None:
        if row in self._rule_rows:
            self._rule_rows.remove(row)
        self.rules_layout.removeWidget(row)
        row.deleteLater()
        if not self._rule_rows:
            self._add_rule_row({"match_mode": "contains", "pattern": "", "description": ""})

    def _clear_rule_rows(self) -> None:
        for row in list(self._rule_rows):
            self.rules_layout.removeWidget(row)
            row.deleteLater()
        self._rule_rows.clear()

    def _step_threshold(self, delta: float) -> None:
        value = max(self.threshold_spin.minimum(), min(self.threshold_spin.maximum(), self.threshold_spin.value() + delta))
        self.threshold_spin.setValue(round(value, 1))

    def _refresh_current_wifi(self, show_message: bool = True) -> None:
        self._current_ssid = get_current_ssid()
        self._update_current_wifi_label()
        if show_message and self._current_ssid is None:
            self._show_info(self._t("settings.wifi_section"), self._t("settings.no_wifi"))

    def _update_current_wifi_label(self) -> None:
        ssid = self._current_ssid or self._t("settings.no_wifi_value")
        self.current_wifi_label.setText(self._t("settings.current_wifi", ssid=ssid))

    def _test_all_rules(self) -> None:
        if not self._rule_rows:
            self._show_info(self._t("settings.wifi_section"), self._t("settings.no_rules"))
            return
        self._refresh_current_wifi(show_message=False)
        for row in self._rule_rows:
            self._test_rule_row(row, show_empty=False)

    def _test_rule_row(self, row: _WifiRuleRow, show_empty: bool = True) -> None:
        self._refresh_current_wifi(show_message=False)
        rule = row.rule()

        if not rule["pattern"]:
            if show_empty:
                self._show_warning(self._t("common.error"), self._t("settings.rule_empty"))
            row.set_result("settings.rule_empty_short", "#856404")
            return

        error = validate_wifi_rule(rule)
        if error == "regex":
            row.set_result("settings.invalid_regex_short", "#721C24")
            self._show_warning(self._t("common.error"), self._t("settings.invalid_regex"))
            return

        if self._current_ssid is None:
            row.set_result("settings.no_wifi_short", "#856404")
            return

        if match_wifi_rule(self._current_ssid, rule):
            row.set_result("settings.match_yes", "#155724")
        else:
            row.set_result("settings.match_no", "#721C24")

    def _save(self) -> None:
        rules = self._collect_rules()
        if rules is None:
            return
        save_wifi_rules(rules, self._config)
        set_daily_hours_threshold(self.threshold_spin.value(), self._config)
        self.settings_changed.emit()
        self._show_info(self._t("settings.title"), self._t("settings.saved"))

    def _collect_rules(self) -> list[dict[str, str]] | None:
        rules: list[dict[str, str]] = []
        for row in self._rule_rows:
            rule = row.rule()
            if not row.has_text():
                continue
            error = validate_wifi_rule(rule)
            if error == "pattern":
                self._show_warning(self._t("common.error"), self._t("settings.rule_empty"))
                return None
            if error == "regex":
                self._show_warning(self._t("common.error"), self._t("settings.invalid_regex"))
                return None
            rules.append(rule)
        return rules

    def _show_info(self, title: str, text: str) -> None:
        self._show_message(QMessageBox.Icon.Information, title, text)

    def _show_warning(self, title: str, text: str) -> None:
        self._show_message(QMessageBox.Icon.Warning, title, text)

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
