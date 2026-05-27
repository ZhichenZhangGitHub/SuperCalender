"""Dialog for creating a leave record. White theme."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QComboBox, QDateEdit, QLineEdit, QPushButton,
    QRadioButton, QButtonGroup, QLabel, QMessageBox,
)

from super_calender.services.leave_service import (
    LeaveRecordData,
    get_all_leave_types,
    get_balance,
    delete_leave_record,
    get_leave_records_on_date,
    get_manual_attendance_amount,
)
from super_calender.utils.i18n import I18n


class LeaveDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._t = I18n.t
        self._result: LeaveRecordData | None = None

        self.setWindowTitle(self._t("leave.new_title"))
        self.setMinimumWidth(460)
        self.setModal(True)
        self.setStyleSheet(self._qss())

        self._leave_types = get_all_leave_types()
        self._build_ui()
        self._update_balance_display()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self.type_combo = QComboBox()
        self.type_combo.setMinimumHeight(36)
        for lt in self._leave_types:
            bal = get_balance(lt.id, date.today().year)
            remaining = bal.total_days - bal.used_days
            label = f"{lt.name}  ({self._t('leave.remaining')}: {remaining:.1f})"
            self.type_combo.addItem(label, lt.id)
        self.type_combo.currentIndexChanged.connect(self._update_balance_display)
        form.addRow(self._t("leave.type") + ":", self.type_combo)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setMinimumHeight(36)
        form.addRow(self._t("leave.date") + ":", self.date_edit)

        self.full_radio = QRadioButton(self._t("leave.full_day"))
        self.half_radio = QRadioButton(self._t("leave.half_day"))
        self.full_radio.setChecked(True)
        self.duration_group = QButtonGroup(self)
        self.duration_group.addButton(self.full_radio, 0)
        self.duration_group.addButton(self.half_radio, 1)

        dur_layout = QHBoxLayout()
        dur_layout.addWidget(self.full_radio)
        dur_layout.addWidget(self.half_radio)
        dur_layout.addStretch()
        form.addRow(self._t("leave.duration") + ":", dur_layout)

        self.reason_edit = QLineEdit()
        self.reason_edit.setPlaceholderText(self._t("leave.reason_placeholder"))
        self.reason_edit.setMinimumHeight(36)
        form.addRow(self._t("leave.reason") + ":", self.reason_edit)

        layout.addLayout(form)

        self.balance_label = QLabel()
        self.balance_label.setWordWrap(True)
        self.balance_label.setStyleSheet("color: #6C757D; font-size: 12px; padding: 6px 0;")
        layout.addWidget(self.balance_label)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        btn_layout.addStretch()
        cancel_btn = QPushButton(self._t("common.cancel"))
        cancel_btn.setMinimumSize(92, 36)
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(self._t("common.confirm"))
        save_btn.setObjectName("saveBtn")
        save_btn.setMinimumSize(92, 36)
        save_btn.clicked.connect(self._save)
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)

    def _update_balance_display(self) -> None:
        type_id = self.type_combo.currentData()
        if type_id is None:
            return
        lt = next((t for t in self._leave_types if t.id == type_id), None)
        if lt is None:
            return
        bal = get_balance(type_id, date.today().year)
        remaining = bal.total_days - bal.used_days
        if lt.default_days is None:
            self.balance_label.setText(f"{lt.name}: {self._t('leave.unlimited')} ({self._t('leave.used')}: {bal.used_days:.1f})")
        else:
            self.balance_label.setText(f"{lt.name}: {self._t('leave.remaining')} {remaining:.1f} / {bal.total_days:.1f} {self._t('leave.days_unit')}")

    def _save(self) -> None:
        type_id = self.type_combo.currentData()
        if type_id is None:
            return
        dt = self.date_edit.date().toPython()
        is_half = self.half_radio.isChecked()
        total = 0.5 if is_half else 1.0
        reason = self.reason_edit.text().strip()
        existing = get_leave_records_on_date(dt)
        existing_leave_amount = sum(0.5 if rec.is_half_day else 1.0 for rec in existing)
        manual_attendance_amount = get_manual_attendance_amount(dt)

        if is_half:
            if any(not rec.is_half_day for rec in existing):
                QMessageBox.warning(self, self._t("common.error"), self._t("leave.half_day_full_conflict"))
                return
            if existing_leave_amount + manual_attendance_amount + total > 1.0:
                QMessageBox.warning(self, self._t("common.error"), self._t("leave.half_day_slot_limit"))
                return
        else:
            for rec in existing:
                if rec.id is not None:
                    delete_leave_record(rec.id)

        self._result = LeaveRecordData(
            leave_type_id=type_id, start_date=dt.isoformat(), end_date=dt.isoformat(),
            total_days=total, is_half_day=is_half, reason=reason,
        )
        self.done(QDialog.DialogCode.Accepted)

    def result(self) -> LeaveRecordData | None:
        return self._result

    def _qss(self) -> str:
        return """
        QDialog { background-color: #FFFFFF; color: #212529; }
        QComboBox, QDateEdit, QLineEdit {
            background-color: #FFFFFF;
            color: #212529;
            border: 1px solid #DEE2E6;
            border-radius: 6px;
            padding: 5px 10px;
            font-size: 13px;
        }
        QComboBox:focus, QDateEdit:focus, QLineEdit:focus { border-color: #0D6EFD; }
        QComboBox:hover, QDateEdit:hover, QLineEdit:hover { border-color: #ADB5BD; }
        QComboBox QAbstractItemView {
            background-color: #FFFFFF;
            color: #212529;
            selection-background-color: #E9ECEF;
            border: 1px solid #DEE2E6;
        }
        QRadioButton { color: #212529; font-size: 13px; spacing: 6px; min-height: 26px; }
        QRadioButton::indicator { width: 16px; height: 16px; }
        QLabel { color: #212529; font-size: 13px; }
        QPushButton {
            background-color: #E9ECEF;
            color: #212529;
            border: none;
            border-radius: 6px;
            padding: 8px 18px;
            font-size: 13px;
        }
        QPushButton:hover { background-color: #DEE2E6; }
        QPushButton#saveBtn {
            background-color: #0D6EFD;
            color: #FFFFFF;
            font-weight: bold;
        }
        QPushButton#saveBtn:hover { background-color: #0B5ED7; }
        """
