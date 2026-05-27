"""Leave management page: leave types + leave records with CRUD. White theme."""

from __future__ import annotations

import sqlite3
from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QMessageBox,
    QScrollArea,
    QFrame,
    QSizePolicy,
    QDialog,
    QFormLayout,
    QDoubleSpinBox,
)

from super_calender.services.leave_service import (
    LeaveTypeData,
    get_all_leave_types,
    create_leave_type,
    update_leave_type,
    delete_leave_type,
    get_leave_records,
    create_leave_record,
    delete_leave_record,
    get_balance,
    get_leave_type,
    update_balance_total,
    clear_day_type,
)
from super_calender.utils.i18n import I18n
from super_calender.ui.widgets.leave_type_dialog import LeaveTypeDialog
from super_calender.ui.widgets.leave_dialog import LeaveDialog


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
QTableWidget::item:selected { background-color: #E9ECEF; color: #212529; }
QHeaderView::section {
    background-color: #F8F9FA;
    color: #495057;
    border: none;
    border-bottom: 2px solid #DEE2E6;
    padding: 8px;
    font-weight: bold;
    font-size: 12px;
}
QPushButton#addBtn {
    background-color: #0D6EFD;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 6px 16px;
    font-size: 13px;
    font-weight: bold;
}
QPushButton#addBtn:hover { background-color: #0B5ED7; }
QPushButton#dangerBtn {
    background-color: #DC3545;
    color: #FFFFFF;
    border: none;
    border-radius: 4px;
    padding: 2px 10px;
    font-size: 12px;
}
QPushButton#dangerBtn:hover { background-color: #C82333; }
QPushButton#editBtn {
    background-color: #6C757D;
    color: #FFFFFF;
    border: none;
    border-radius: 4px;
    padding: 2px 10px;
    font-size: 12px;
}
QPushButton#editBtn:hover { background-color: #5A6268; }
"""


class _BalanceDialog(QDialog):
    def __init__(self, type_name: str, year: int, current_total: float, parent=None):
        super().__init__(parent)
        self._t = I18n.t
        self.setWindowTitle(self._t("leave.balance_edit_title"))
        self.setMinimumWidth(440)
        self.setModal(True)
        self.setStyleSheet(self._qss())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        prompt = QLabel(self._t("leave.balance_current_quota", year=year, name=type_name) + ":")
        prompt.setWordWrap(True)
        prompt.setStyleSheet("color: #212529; font-size: 13px; font-weight: bold;")
        layout.addWidget(prompt)

        self.total_spin = QDoubleSpinBox()
        self.total_spin.setRange(0, 365)
        self.total_spin.setDecimals(1)
        self.total_spin.setSingleStep(0.5)
        self.total_spin.setValue(current_total)
        self.total_spin.setSuffix(" " + self._t("leave.days_unit"))
        self.total_spin.setMinimumHeight(36)
        self.total_spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)

        stepper = QWidget()
        stepper_layout = QHBoxLayout(stepper)
        stepper_layout.setContentsMargins(0, 0, 0, 0)
        stepper_layout.setSpacing(6)

        minus_btn = QPushButton("-")
        minus_btn.setObjectName("stepBtn")
        minus_btn.setFixedSize(34, 32)
        minus_btn.setAutoRepeat(True)
        minus_btn.clicked.connect(lambda: self._step_total(-0.5))

        plus_btn = QPushButton("+")
        plus_btn.setObjectName("stepBtn")
        plus_btn.setFixedSize(34, 32)
        plus_btn.setAutoRepeat(True)
        plus_btn.clicked.connect(lambda: self._step_total(0.5))

        stepper_layout.addWidget(minus_btn)
        stepper_layout.addWidget(self.total_spin, 1)
        stepper_layout.addWidget(plus_btn)

        layout.addWidget(stepper)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        btn_layout.addStretch()
        cancel_btn = QPushButton(self._t("common.cancel"))
        cancel_btn.setMinimumSize(92, 36)
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(self._t("common.save"))
        save_btn.setObjectName("saveBtn")
        save_btn.setMinimumSize(92, 36)
        save_btn.clicked.connect(self.accept)
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)

    def value(self) -> float:
        return self.total_spin.value()

    def _step_total(self, delta: float) -> None:
        value = max(self.total_spin.minimum(), min(self.total_spin.maximum(), self.total_spin.value() + delta))
        self.total_spin.setValue(round(value, 1))

    def _qss(self) -> str:
        return """
        QDialog { background-color: #FFFFFF; color: #212529; }
        QDoubleSpinBox {
            background-color: #FFFFFF;
            color: #212529;
            border: 1px solid #DEE2E6;
            border-radius: 6px;
            padding: 5px 10px;
            font-size: 13px;
        }
        QDoubleSpinBox:focus { border-color: #0D6EFD; }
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


class _TypeCard(QFrame):
    edit_requested = Signal(int)
    delete_requested = Signal(int)
    balance_edit_requested = Signal(int, int)

    def __init__(self, lt: LeaveTypeData, balance, parent=None):
        super().__init__(parent)
        self._lt = lt
        self.setMinimumHeight(76)
        self.setFrameStyle(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            f"_TypeCard {{ background-color: #FFFFFF; border: 1px solid #DEE2E6;"
            f" border-left: 3px solid {lt.color}; border-radius: 6px; }}"
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)

        dot = QLabel()
        dot.setFixedSize(14, 14)
        dot.setStyleSheet(f"background-color: {lt.color}; border-radius: 7px; border: 1px solid #DEE2E6;")
        layout.addWidget(dot)

        info_widget = QWidget()
        info_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        info_layout = QVBoxLayout(info_widget)
        info_layout.setContentsMargins(0, 0, 0, 0)
        info_layout.setSpacing(2)

        name_label = QLabel(lt.name)
        name_label.setStyleSheet("color: #212529; font-weight: bold; font-size: 14px;")
        info_layout.addWidget(name_label)

        remaining = balance.total_days - balance.used_days
        balance_text = f"{I18n.t('leave.remaining')}: {remaining:.1f} / {balance.total_days:.1f} {I18n.t('leave.days_unit')}"
        if lt.carry_over:
            balance_text += f"  |  {I18n.t('leave_type.carry_over')}: {I18n.t('leave_type.max_carry')} {lt.carry_max}{I18n.t('leave.days_unit')}"
        balance_label = QLabel(balance_text)
        balance_label.setStyleSheet("color: #6C757D; font-size: 12px;")
        info_layout.addWidget(balance_label)

        wio_label = QLabel(
            I18n.t("leave_type.affects_wio_yes") if lt.affects_wio else I18n.t("leave_type.affects_wio_no")
        )
        wio_label.setStyleSheet("color: #ADB5BD; font-size: 11px;")
        info_layout.addWidget(wio_label)

        layout.addWidget(info_widget, 1)

        actions = QWidget()
        actions.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        actions_layout = QHBoxLayout(actions)
        actions_layout.setContentsMargins(8, 0, 0, 0)
        actions_layout.setSpacing(8)

        yr = balance.year if hasattr(balance, 'year') else date.today().year
        quota_btn = QPushButton(I18n.t("leave.balance_edit_action"))
        quota_btn.setMinimumSize(76, 30)
        quota_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        quota_btn.setStyleSheet(self._button_qss("#198754", "#157347"))
        quota_btn.clicked.connect(lambda c, tid=lt.id, y=yr: self.balance_edit_requested.emit(tid, y))
        actions_layout.addWidget(quota_btn)

        edit_btn = QPushButton(I18n.t("leave_type.edit_action"))
        edit_btn.setMinimumSize(76, 30)
        edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_btn.setStyleSheet(self._button_qss("#0D6EFD", "#0B5ED7"))
        edit_btn.clicked.connect(lambda c, tid=lt.id: self.edit_requested.emit(tid))
        actions_layout.addWidget(edit_btn)

        del_btn = QPushButton(I18n.t("leave_type.delete_action"))
        del_btn.setMinimumSize(76, 30)
        del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.setStyleSheet(self._button_qss("#DC3545", "#C82333"))
        del_btn.clicked.connect(lambda c, tid=lt.id: self.delete_requested.emit(tid))
        actions_layout.addWidget(del_btn)
        layout.addWidget(actions, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    @staticmethod
    def _button_qss(color: str, hover_color: str) -> str:
        return f"""
        QPushButton {{
            background-color: {color};
            color: #FFFFFF;
            border: none;
            border-radius: 4px;
            padding: 5px 12px;
            font-size: 12px;
            font-weight: bold;
        }}
        QPushButton:hover {{ background-color: {hover_color}; }}
        """


class LeavePage(QWidget):
    data_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._t = I18n.t
        self.setStyleSheet("QWidget { background-color: #FFFFFF; }")
        self.setStyleSheet(PAGE_QSS)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        # ── Leave Types ──
        th = QHBoxLayout()
        tt = QLabel(self._t("leave.section_types"))
        tt.setStyleSheet("color: #212529; font-size: 16px; font-weight: bold;")
        th.addWidget(tt)
        th.addStretch()
        atb = QPushButton("+ " + self._t("leave.add_type"))
        atb.setObjectName("addBtn")
        atb.setCursor(Qt.CursorShape.PointingHandCursor)
        atb.clicked.connect(self._add_leave_type)
        th.addWidget(atb)
        layout.addLayout(th)

        self.types_scroll = QScrollArea()
        self.types_scroll.setWidgetResizable(True)
        self.types_scroll.setFixedHeight(200)
        self.types_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self.types_container = QWidget()
        self.types_container.setStyleSheet("background: transparent;")
        self.types_layout = QVBoxLayout(self.types_container)
        self.types_layout.setContentsMargins(0, 0, 0, 0)
        self.types_layout.setSpacing(6)
        self.types_layout.addStretch()
        self.types_scroll.setWidget(self.types_container)
        layout.addWidget(self.types_scroll)

        # ── Records ──
        rh = QHBoxLayout()
        rt = QLabel(self._t("leave.section_records"))
        rt.setStyleSheet("color: #212529; font-size: 16px; font-weight: bold;")
        rh.addWidget(rt)
        rh.addStretch()
        arb = QPushButton("+ " + self._t("leave.add_record"))
        arb.setObjectName("addBtn")
        arb.setCursor(Qt.CursorShape.PointingHandCursor)
        arb.clicked.connect(self._add_leave_record)
        rh.addWidget(arb)
        layout.addLayout(rh)

        self.records_table = QTableWidget()
        self.records_table.setColumnCount(6)
        self.records_table.setHorizontalHeaderLabels([
            self._t("leave.date"), self._t("leave.type"), self._t("leave.duration"),
            self._t("leave.reason"), self._t("leave.created"), "",
        ])
        self.records_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.records_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.records_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.records_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.records_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.records_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.records_table.setColumnWidth(5, 60)
        self.records_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.records_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.records_table.verticalHeader().setVisible(False)
        layout.addWidget(self.records_table, 1)

        self.refresh()

    def refresh(self) -> None:
        self._load_types()
        self._load_records()

    def on_language_changed(self, lang: str) -> None:
        self.refresh()

    def _load_types(self) -> None:
        # Destroy entire container and rebuild — no stale widget risks
        self.types_container = QWidget()
        self.types_container.setStyleSheet("background: transparent;")
        self.types_layout = QVBoxLayout(self.types_container)
        self.types_layout.setContentsMargins(0, 0, 0, 0)
        self.types_layout.setSpacing(6)
        self.types_layout.addStretch()
        self.types_scroll.setWidget(self.types_container)

        year = date.today().year
        for lt in get_all_leave_types():
            bal = get_balance(lt.id, year)
            card = _TypeCard(lt, bal)
            card.edit_requested.connect(self._edit_leave_type)
            card.delete_requested.connect(self._delete_leave_type)
            card.balance_edit_requested.connect(self._edit_balance)
            self.types_layout.insertWidget(self.types_layout.count() - 1, card)

    def _add_leave_type(self) -> None:
        dlg = LeaveTypeDialog(self)
        if dlg.exec():
            data = dlg.result()
            if data:
                try:
                    create_leave_type(data)
                except sqlite3.IntegrityError:
                    QMessageBox.warning(self, self._t("common.error"), self._t("leave_type.name_exists"))
                    return
                self._load_types()
                self.data_changed.emit()

    def _edit_leave_type(self, type_id: int) -> None:
        lt = get_leave_type(type_id)
        if lt is None:
            return
        dlg = LeaveTypeDialog(self, lt)
        if dlg.exec():
            data = dlg.result()
            if data:
                try:
                    update_leave_type(data)
                except sqlite3.IntegrityError:
                    QMessageBox.warning(self, self._t("common.error"), self._t("leave_type.name_exists"))
                    return
                self._load_types()
                self._load_records()
                self.data_changed.emit()

    def _delete_leave_type(self, type_id: int) -> None:
        reply = QMessageBox.question(
            self, self._t("common.confirm"), self._t("leave_type.delete_confirm"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            if not delete_leave_type(type_id):
                QMessageBox.warning(self, self._t("common.error"), self._t("leave_type.delete_failed"))
                return
            self._load_types()
            self._load_records()
            self.data_changed.emit()

    def _edit_balance(self, leave_type_id: int, year: int) -> None:
        lt = get_leave_type(leave_type_id)
        if lt is None:
            return
        bal = get_balance(leave_type_id, year)
        dlg = _BalanceDialog(lt.name, year, bal.total_days, self)
        if dlg.exec():
            update_balance_total(leave_type_id, year, dlg.value())
            self._load_types()

    def _load_records(self) -> None:
        records = get_leave_records()
        self.records_table.setRowCount(len(records))
        for i, rec in enumerate(records):
            self.records_table.setItem(i, 0, QTableWidgetItem(rec.start_date))
            self.records_table.setItem(i, 1, QTableWidgetItem(rec.leave_type_name))
            dur = "0.5" if rec.is_half_day else "1"
            self.records_table.setItem(i, 2, QTableWidgetItem(dur))
            self.records_table.setItem(i, 3, QTableWidgetItem(rec.reason))
            self.records_table.setItem(i, 4, QTableWidgetItem(rec.created_at[:10] if rec.created_at else ""))
            del_btn = QPushButton(self._t("common.delete"))
            del_btn.setObjectName("dangerBtn")
            del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            del_btn.clicked.connect(lambda checked, rid=rec.id: self._delete_leave_record(rid))
            self.records_table.setCellWidget(i, 5, del_btn)

    def _add_leave_record(self) -> None:
        dlg = LeaveDialog(self)
        if dlg.exec():
            data = dlg.result()
            if data:
                create_leave_record(data)
                self._load_records()
                self._load_types()
                self.data_changed.emit()

    def _delete_leave_record(self, record_id: int) -> None:
        reply = QMessageBox.question(
            self, self._t("common.confirm"), self._t("leave.delete_confirm"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            # Get the date before deleting so we can clear day_type
            from super_calender.services.leave_service import get_leave_records
            recs = get_leave_records()
            rec = next((r for r in recs if r.id == record_id), None)
            if rec:
                from datetime import date as dt_mod
                clear_day_type(dt_mod.fromisoformat(rec.start_date))
            delete_leave_record(record_id)
            self._load_records()
            self._load_types()
            self.data_changed.emit()
