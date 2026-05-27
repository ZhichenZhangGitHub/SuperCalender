"""Custom QCalendarWidget with color-coded date cells and rich context menu.

White theme. All date status stored in day_types table (single source of truth).
"""

from __future__ import annotations

from datetime import date as py_date

from PySide6.QtCore import QDate, Qt, Signal, QLocale, QPoint
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QIcon
from PySide6.QtWidgets import QCalendarWidget, QMenu, QMessageBox

from super_calender.database.connection import get_connection
from super_calender.services.date_status import (
    DateStatusResolver, TYPE_COLORS, TYPE_TEXT_COLORS,
    TODAY_BORDER_COLOR, TODAY_BORDER_WIDTH,
)
from super_calender.services.leave_service import (
    get_all_leave_types,
    toggle_leave_for_date, toggle_wioe, toggle_public_holiday,
    toggle_workday_override, set_manual_attendance, clear_manual_attendance,
    clear_all_for_date,
)
from super_calender.utils.i18n import I18n


CALENDAR_QSS = """
QCalendarWidget { background-color: #FFFFFF; border: 1px solid #DEE2E6; border-radius: 6px; }
QCalendarWidget QWidget#qt_calendar_navigationbar {
    background-color: #F8F9FA; border-bottom: 1px solid #DEE2E6; padding: 4px;
}
QCalendarWidget QToolButton {
    color: #212529; background-color: #E9ECEF; border: none;
    border-radius: 4px; padding: 4px 12px; font-size: 14px; font-weight: bold; min-width: 30px;
}
QCalendarWidget QToolButton:hover { background-color: #DEE2E6; }
QCalendarWidget QToolButton::menu-indicator { image: none; }
QCalendarWidget QSpinBox {
    background-color: #E9ECEF; color: #212529; border: none;
    border-radius: 4px; padding: 4px 8px; font-size: 14px; font-weight: bold;
}
QCalendarWidget QAbstractItemView:enabled {
    background-color: #F8F9FA; color: #6C757D;
    selection-background-color: transparent; selection-color: #212529; font-size: 12px;
}
QCalendarWidget QAbstractItemView:disabled { color: #CED4DA; }
QMenu {
    background-color: #FFFFFF; color: #212529; border: 1px solid #DEE2E6;
    border-radius: 8px; padding: 4px;
}
QMenu::item { padding: 6px 28px 6px 12px; border-radius: 4px; }
QMenu::item:selected { background-color: #E9ECEF; }
QMenu::separator { height: 1px; background: #DEE2E6; margin: 4px 8px; }
"""


class LeaveCalendarWidget(QCalendarWidget):
    month_changed = Signal(int, int)
    data_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._resolver = DateStatusResolver()
        self._setup_appearance()
        self._connect_signals()

    def _setup_appearance(self) -> None:
        self.setStyleSheet(CALENDAR_QSS)
        self.setGridVisible(True)
        self.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        self.setHorizontalHeaderFormat(QCalendarWidget.HorizontalHeaderFormat.ShortDayNames)
        self.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        self.setNavigationBarVisible(True)
        self._apply_locale()

    def _apply_locale(self) -> None:
        lang = I18n._lang
        self.setLocale(QLocale(QLocale.Language.Chinese if lang == "zh_CN" else QLocale.Language.English))

    def _connect_signals(self) -> None:
        self.currentPageChanged.connect(self._on_page_changed)
        self.clicked.connect(self._on_date_clicked)

    def _on_page_changed(self, year: int, month: int) -> None:
        self._resolver.load_month(year, month)
        self.month_changed.emit(year, month)
        self.updateCells()
        self.repaint()

    def refresh(self) -> None:
        self._resolver.load_month(self.yearShown(), self.monthShown())
        self.updateCells()
        self.repaint()

    def set_language(self, lang: str) -> None:
        self.setLocale(QLocale(QLocale.Language.Chinese if lang == "zh_CN" else QLocale.Language.English))

    # ── Context menu ───────────────────────────────────────────────

    def _on_date_clicked(self, qdate: QDate) -> None:
        dt = qdate.toPython()
        day_type = self._resolver.get_type(dt)
        is_workday = not (dt.weekday() >= 5) or day_type == "workday"
        is_weekend = day_type == "weekend"

        menu = QMenu(self)

        # ── Leave types (only on workdays) ──
        all_types = get_all_leave_types()
        if all_types and is_workday:
            h = menu.addAction(I18n.t("calendar.menu.leave_types"))
            h.setEnabled(False)
            f = h.font()
            f.setBold(True)
            h.setFont(f)

            active_lt_name = self._get_active_leave_name(dt)
            for lt in all_types:
                active = lt.name == active_lt_name
                pref = "\u2713  " if active else "    "
                a = menu.addAction(f"{pref}{lt.name}")
                a.setData({"action": "leave", "type_id": lt.id})
                pix = QPixmap(12, 12)
                pix.fill(QColor(lt.color))
                a.setIcon(QIcon(pix))
            menu.addSeparator()

        # ── WIOE + Public Holiday (only on workdays) ──
        if is_workday:
            w_pre = "\u2713  " if day_type == "wioe" else "    "
            a = menu.addAction(f"{w_pre}{I18n.t('calendar.menu.wioe')}")
            a.setData({"action": "wioe"})
            pix = QPixmap(12, 12)
            pix.fill(QColor(TYPE_COLORS["wioe"]))
            a.setIcon(QIcon(pix))

            p_pre = "\u2713  " if day_type == "public_holiday" else "    "
            a = menu.addAction(f"{p_pre}{I18n.t('calendar.menu.public_holiday')}")
            a.setData({"action": "public_holiday"})
            pix = QPixmap(12, 12)
            pix.fill(QColor(TYPE_COLORS["public_holiday"]))
            a.setIcon(QIcon(pix))

        # ── WIO/WFH (only on workdays) ──
        if is_workday:
            is_manual_half = day_type in ("wio", "wfh") and self._resolver.is_half_day(dt)

            wio_pre = "\u2713  " if day_type == "wio" and not is_manual_half else "    "
            a = menu.addAction(f"{wio_pre}{I18n.t('attendance.mark_wio')}")
            a.setData({"action": "manual_wio"})
            pix = QPixmap(12, 12)
            pix.fill(QColor(TYPE_COLORS["wio"]))
            a.setIcon(QIcon(pix))

            wio_half_pre = "\u2713  " if day_type == "wio" and is_manual_half else "    "
            a = menu.addAction(f"{wio_half_pre}{I18n.t('attendance.mark_wio_half')}")
            a.setData({"action": "manual_wio_half"})
            pix = QPixmap(12, 12)
            pix.fill(QColor(TYPE_COLORS["wio"]))
            a.setIcon(QIcon(pix))

            wfh_pre = "\u2713  " if day_type == "wfh" and not is_manual_half else "    "
            a = menu.addAction(f"{wfh_pre}{I18n.t('attendance.mark_wfh')}")
            a.setData({"action": "manual_wfh"})
            pix = QPixmap(12, 12)
            pix.fill(QColor(TYPE_COLORS["wfh"]))
            a.setIcon(QIcon(pix))

            wfh_half_pre = "\u2713  " if day_type == "wfh" and is_manual_half else "    "
            a = menu.addAction(f"{wfh_half_pre}{I18n.t('attendance.mark_wfh_half')}")
            a.setData({"action": "manual_wfh_half"})
            pix = QPixmap(12, 12)
            pix.fill(QColor(TYPE_COLORS["wfh"]))
            a.setIcon(QIcon(pix))

            if day_type in ("wio", "wfh"):
                a = menu.addAction(I18n.t("attendance.clear_override"))
                a.setData({"action": "clear_manual"})

        # ── Workday override (always) ──
        menu.addSeparator()
        ov = I18n.t("calendar.menu.make_workday") if is_weekend else I18n.t("calendar.menu.make_weekend")
        a = menu.addAction(f"    {ov}")
        a.setData({"action": "workday_override"})

        # ── Clear ──
        if day_type not in ("workday", "weekend"):
            menu.addSeparator()
            a = menu.addAction(I18n.t("calendar.menu.clear_all"))
            a.setData({"action": "clear"})

        action = menu.exec(self.mapToGlobal(self._cell_center()))
        if action is None or not isinstance(action.data(), dict):
            return

        act = action.data()["action"]
        if act == "leave":
            toggle_leave_for_date(action.data()["type_id"], dt)
        elif act == "wioe":
            toggle_wioe(dt)
        elif act == "public_holiday":
            toggle_public_holiday(dt)
        elif act == "manual_wio":
            set_manual_attendance(dt, "wio")
        elif act == "manual_wio_half":
            if not set_manual_attendance(dt, "wio", is_half_day=True):
                QMessageBox.warning(
                    self, I18n.t("common.error"), I18n.t("attendance.half_day_conflict")
                )
        elif act == "manual_wfh":
            set_manual_attendance(dt, "wfh")
        elif act == "manual_wfh_half":
            if not set_manual_attendance(dt, "wfh", is_half_day=True):
                QMessageBox.warning(
                    self, I18n.t("common.error"), I18n.t("attendance.half_day_conflict")
                )
        elif act == "clear_manual":
            clear_manual_attendance(dt)
        elif act == "workday_override":
            toggle_workday_override(dt)
        elif act == "clear":
            clear_all_for_date(dt)

        self.refresh()
        self.data_changed.emit()

    def _cell_center(self) -> QPoint:
        from PySide6.QtGui import QCursor
        return self.mapFromGlobal(QCursor.pos())

    def _get_active_leave_name(self, dt: py_date) -> str | None:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT lt.name FROM leave_records lr JOIN leave_types lt ON lr.leave_type_id=lt.id"
            " WHERE lr.start_date<=? AND lr.end_date>=? ORDER BY lr.id",
            (dt.isoformat(), dt.isoformat()),
        )
        row = cur.fetchone()
        if row:
            conn.close()
            return row["name"]
        cur.execute(
            "SELECT lt.name FROM day_types dt2 JOIN leave_types lt ON dt2.leave_type_id=lt.id"
            " WHERE dt2.date=? AND dt2.type='leave'",
            (dt.isoformat(),),
        )
        row = cur.fetchone()
        conn.close()
        return row["name"] if row else None

    # ── paintCell ───────────────────────────────────────────────────

    def paintCell(self, painter: QPainter, rect, qdate: QDate) -> None:
        dt = qdate.toPython()
        color = self._resolver.get_color(dt)
        day_type = self._resolver.get_type(dt)
        is_today = self._resolver.is_today(dt)
        is_manual = self._resolver.is_manual(dt)
        is_half_day = self._resolver.is_half_day(dt)
        is_adjacent_month = qdate.year() != self.yearShown() or qdate.month() != self.monthShown()

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if is_half_day:
            base_type = "weekend" if dt.weekday() >= 5 else "workday"
            painter.fillRect(rect, QColor(TYPE_COLORS[base_type]))
            half_colors = self._resolver.get_half_day_colors(dt) or [color]
            painter.setBrush(QColor(half_colors[0]))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon([
                QPoint(rect.left(), rect.top()),
                QPoint(rect.right(), rect.top()),
                QPoint(rect.left(), rect.bottom()),
            ])
            if len(half_colors) > 1:
                painter.setBrush(QColor(half_colors[1]))
                painter.drawPolygon([
                    QPoint(rect.right(), rect.top()),
                    QPoint(rect.right(), rect.bottom()),
                    QPoint(rect.left(), rect.bottom()),
                ])
            painter.setBrush(Qt.BrushStyle.NoBrush)
        else:
            painter.fillRect(rect, QColor(color))
        if is_adjacent_month:
            overlay = QColor("#FFFFFF")
            overlay.setAlpha(145)
            painter.fillRect(rect, overlay)
        painter.setPen(QColor("#E9ECEF" if is_adjacent_month else "#CED4DA"))
        painter.drawRect(rect)

        if is_today:
            pen = QPen(QColor(TODAY_BORDER_COLOR), TODAY_BORDER_WIDTH)
            painter.setPen(pen)
            painter.drawRect(rect.adjusted(1, 1, -1, -1))

        if is_manual:
            painter.setBrush(QColor("#0D6EFD"))
            painter.setPen(Qt.PenStyle.NoPen)
            s = 7
            painter.drawPolygon([
                QPoint(rect.right() - s, rect.top()),
                QPoint(rect.right(), rect.top()),
                QPoint(rect.right(), rect.top() + s),
            ])

        tc = "#ADB5BD" if is_adjacent_month else TYPE_TEXT_COLORS.get(day_type, "#212529")
        painter.setPen(QColor(tc))
        font = painter.font()
        if is_today:
            font.setBold(True)
            ps = font.pointSize()
            font.setPointSize(ps + 1 if ps > 0 else 10)
        else:
            font.setBold(False)
        painter.setFont(font)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(qdate.day()))
        painter.restore()
