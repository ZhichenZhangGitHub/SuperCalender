"""Dialog for creating or editing a leave type. White theme."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLineEdit, QDoubleSpinBox, QCheckBox, QPushButton,
    QLabel, QColorDialog, QMessageBox, QWidget,
)

from super_calender.services.leave_service import LeaveTypeData
from super_calender.utils.i18n import I18n


class LeaveTypeDialog(QDialog):
    def __init__(self, parent=None, leave_type: LeaveTypeData | None = None):
        super().__init__(parent)
        self._t = I18n.t
        self._leave_type = leave_type
        self._is_edit = leave_type is not None
        self._selected_color = leave_type.color if leave_type else "#4CAF50"
        self._result: LeaveTypeData | None = None

        self.setWindowTitle(
            self._t("leave_type.edit_title") if self._is_edit else self._t("leave_type.new_title")
        )
        self.setMinimumWidth(500)
        self.setModal(True)
        self.setStyleSheet(self._qss())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self.name_edit = QLineEdit(leave_type.name if leave_type else "")
        self.name_edit.setPlaceholderText(self._t("leave_type.name_placeholder"))
        self.name_edit.setMinimumHeight(36)
        form.addRow(self._t("leave_type.name") + ":", self.name_edit)

        self.days_spin: QDoubleSpinBox | None = None
        if not self._is_edit:
            self.days_spin = QDoubleSpinBox()
            self.days_spin.setRange(0, 365)
            self.days_spin.setDecimals(1)
            self.days_spin.setSingleStep(0.5)
            self.days_spin.setValue(10)
            self.days_spin.setSuffix(" " + self._t("leave.days_unit"))
            self.days_spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
            self.days_spin.setMinimumHeight(36)
            days_stepper, _, _ = self._create_stepper(self.days_spin)
            form.addRow(self._t("leave_type.default_days") + ":", days_stepper)
            hint = QLabel(self._t("leave_type.days_hint"))
            hint.setWordWrap(True)
            hint.setStyleSheet("color: #6C757D; font-size: 11px; margin-left: 4px;")
            form.addRow("", hint)

        self.carry_check = QCheckBox(self._t("leave_type.carry_over"))
        self.carry_check.setChecked(leave_type.carry_over if leave_type else False)
        self.carry_spin = QDoubleSpinBox()
        self.carry_spin.setRange(0, 365)
        self.carry_spin.setDecimals(1)
        self.carry_spin.setSingleStep(0.5)
        val = leave_type.carry_max if leave_type else 5
        self.carry_spin.setValue(val)
        self.carry_spin.setSuffix(" " + self._t("leave.days_unit"))
        self.carry_spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        self.carry_spin.setMinimumHeight(36)
        carry_stepper, self.carry_minus_btn, self.carry_plus_btn = self._create_stepper(self.carry_spin)
        self.carry_check.toggled.connect(self._set_carry_enabled)

        carry_layout = QHBoxLayout()
        carry_layout.addWidget(self.carry_check)
        carry_layout.addStretch()
        form.addRow("", carry_layout)

        carry_max_layout = QHBoxLayout()
        carry_max_layout.setSpacing(8)
        self.carry_max_label = QLabel(self._t("leave_type.max_carry") + ":")
        carry_max_layout.addWidget(self.carry_max_label)
        carry_max_layout.addWidget(carry_stepper, 1)
        form.addRow("", carry_max_layout)
        self._set_carry_enabled(self.carry_check.isChecked())

        self.wio_check = QCheckBox(self._t("leave_type.affects_wio"))
        self.wio_check.setChecked(leave_type.affects_wio if leave_type else True)
        wio_hint = QLabel(self._t("leave_type.affects_wio_hint"))
        wio_hint.setWordWrap(True)
        wio_hint.setStyleSheet("color: #6C757D; font-size: 11px;")
        wio_widget = QWidget()
        wio_layout = QVBoxLayout(wio_widget)
        wio_layout.setContentsMargins(0, 0, 0, 0)
        wio_layout.setSpacing(3)
        wio_layout.addWidget(self.wio_check)
        wio_layout.addWidget(wio_hint)
        form.addRow("", wio_widget)

        self.color_btn = QPushButton()
        self.color_btn.setFixedSize(32, 32)
        self._update_color_btn()
        self.color_btn.clicked.connect(self._pick_color)
        color_layout = QHBoxLayout()
        color_layout.addWidget(self.color_btn)
        color_layout.addStretch()
        form.addRow(self._t("leave_type.calendar_color") + ":", color_layout)

        layout.addLayout(form)
        layout.addSpacing(8)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        btn_layout.addStretch()
        cancel_btn = QPushButton(self._t("common.cancel"))
        cancel_btn.setMinimumSize(92, 36)
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(self._t("common.save"))
        save_btn.setObjectName("saveBtn")
        save_btn.setMinimumSize(92, 36)
        save_btn.clicked.connect(self._save)
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)

    def result(self) -> LeaveTypeData | None:
        return self._result

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(QColor(self._selected_color), self, self._t("leave_type.pick_color"))
        if color.isValid():
            self._selected_color = color.name()
            self._update_color_btn()

    def _update_color_btn(self) -> None:
        self.color_btn.setStyleSheet(
            f"background-color: {self._selected_color}; border: 2px solid #DEE2E6; border-radius: 6px;"
        )

    def _create_stepper(self, spin: QDoubleSpinBox) -> tuple[QWidget, QPushButton, QPushButton]:
        stepper = QWidget()
        stepper_layout = QHBoxLayout(stepper)
        stepper_layout.setContentsMargins(0, 0, 0, 0)
        stepper_layout.setSpacing(6)

        minus_btn = QPushButton("-")
        minus_btn.setObjectName("stepBtn")
        minus_btn.setFixedSize(34, 32)
        minus_btn.setAutoRepeat(True)
        minus_btn.clicked.connect(lambda: self._step_spin(spin, -0.5))

        plus_btn = QPushButton("+")
        plus_btn.setObjectName("stepBtn")
        plus_btn.setFixedSize(34, 32)
        plus_btn.setAutoRepeat(True)
        plus_btn.clicked.connect(lambda: self._step_spin(spin, 0.5))

        stepper_layout.addWidget(minus_btn)
        stepper_layout.addWidget(spin, 1)
        stepper_layout.addWidget(plus_btn)
        return stepper, minus_btn, plus_btn

    def _step_spin(self, spin: QDoubleSpinBox, delta: float) -> None:
        value = max(spin.minimum(), min(spin.maximum(), spin.value() + delta))
        spin.setValue(round(value, 1))

    def _set_carry_enabled(self, enabled: bool) -> None:
        self.carry_spin.setEnabled(enabled)
        self.carry_minus_btn.setEnabled(enabled)
        self.carry_plus_btn.setEnabled(enabled)
        self.carry_max_label.setEnabled(enabled)

    def _save(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, self._t("common.error"), self._t("leave_type.name_required"))
            return
        self._result = LeaveTypeData(
            id=self._leave_type.id if self._leave_type else None,
            name=name,
            default_days=self._get_default_days(),
            color=self._selected_color,
            carry_over=self.carry_check.isChecked(),
            carry_max=self.carry_spin.value() if self.carry_check.isChecked() else 0,
            affects_wio=self.wio_check.isChecked(),
            is_public_holiday=self._leave_type.is_public_holiday if self._leave_type else False,
            sort_order=self._leave_type.sort_order if self._leave_type else 99,
            is_builtin=self._leave_type.is_builtin if self._leave_type else False,
        )
        self.done(QDialog.DialogCode.Accepted)

    def _get_default_days(self) -> float | None:
        if self._is_edit:
            return self._leave_type.default_days
        if self.days_spin is None:
            return 0
        value = self.days_spin.value()
        return value if value > 0 else None

    def _qss(self) -> str:
        return """
        QDialog { background-color: #FFFFFF; color: #212529; }
        QLineEdit, QDoubleSpinBox {
            background-color: #FFFFFF;
            color: #212529;
            border: 1px solid #DEE2E6;
            border-radius: 6px;
            padding: 5px 10px;
            font-size: 13px;
        }
        QLineEdit:focus, QDoubleSpinBox:focus { border-color: #0D6EFD; }
        QCheckBox { color: #212529; font-size: 13px; min-height: 24px; }
        QCheckBox::indicator { width: 18px; height: 18px; }
        QPushButton {
            background-color: #E9ECEF;
            color: #212529;
            border: none;
            border-radius: 6px;
            padding: 8px 18px;
            font-size: 13px;
        }
        QPushButton:hover { background-color: #DEE2E6; }
        QPushButton#stepBtn {
            background-color: #F8F9FA;
            border: 1px solid #DEE2E6;
            border-radius: 6px;
            padding: 0;
            font-size: 16px;
            font-weight: bold;
        }
        QPushButton#stepBtn:hover { background-color: #E9ECEF; }
        QPushButton#saveBtn {
            background-color: #0D6EFD;
            color: #FFFFFF;
            font-weight: bold;
        }
        QPushButton#saveBtn:hover { background-color: #0B5ED7; }
        QLabel { color: #212529; font-size: 13px; }
        """
