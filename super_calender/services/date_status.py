"""Date status resolution — single source of truth: day_types table."""

from __future__ import annotations

from datetime import date, timedelta

from super_calender.database.connection import get_connection

# Type → color mapping
TYPE_COLORS: dict[str, str] = {
    "workday":        "#FFFFFF",
    "weekend":        "#DEE2E6",
    "leave":          "#FFF3CD",   # fallback, overridden by leave type color
    "wio":            "#D4EDDA",
    "wfh":            "#E2E3BD",
    "wioe":           "#D1ECF1",
    "public_holiday": "#E8DAEF",
}

TYPE_TEXT_COLORS: dict[str, str] = {
    "workday":        "#212529",
    "weekend":        "#6C757D",
    "leave":          "#856404",
    "wio":            "#155724",
    "wfh":            "#6B6B00",
    "wioe":           "#0C5460",
    "public_holiday": "#6F42C1",
}

TODAY_BORDER_COLOR = "#0D6EFD"
TODAY_BORDER_WIDTH = 2


class DateStatusResolver:
    """Loads day_types for the visible calendar range."""

    def __init__(self) -> None:
        self._types: dict[date, str] = {}
        self._leave_type_ids: dict[date, int] = {}
        self._half_day_leave_type_ids: dict[date, list[int]] = {}
        self._half_day_statuses: dict[date, str] = {}
        self._half_days: set[date] = set()
        self._leave_colors: dict[int, str] = {}

    def load_month(self, year: int, month: int) -> None:
        self._types.clear()
        self._leave_type_ids.clear()
        self._half_day_leave_type_ids.clear()
        self._half_day_statuses.clear()
        self._half_days.clear()

        first = date(year, month, 1)
        visible_start = first - timedelta(days=first.weekday())
        visible_end = visible_start + timedelta(days=41)

        # Init defaults: weekday or weekend
        d = visible_start
        while d <= visible_end:
            self._types[d] = "weekend" if d.weekday() >= 5 else "workday"
            d += timedelta(days=1)

        # Load overrides from day_types
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT date, type, leave_type_id, is_half_day FROM day_types WHERE date BETWEEN ? AND ?",
            (visible_start.isoformat(), visible_end.isoformat()),
        )
        for row in cur.fetchall():
            dt = date.fromisoformat(row["date"])
            self._types[dt] = row["type"]
            if row["type"] == "leave" and row["leave_type_id"] is not None:
                self._leave_type_ids[dt] = row["leave_type_id"]
                if row["is_half_day"]:
                    self._half_days.add(dt)
            elif row["type"] in ("wio", "wfh") and row["is_half_day"]:
                self._half_day_statuses[dt] = row["type"]
                self._half_days.add(dt)

        cur.execute(
            """SELECT start_date, end_date, leave_type_id, is_half_day
               FROM leave_records
               WHERE start_date<=? AND end_date>=?
               ORDER BY id""",
            (visible_end.isoformat(), visible_start.isoformat()),
        )
        for row in cur.fetchall():
            start = max(date.fromisoformat(row["start_date"]), visible_start)
            end = min(date.fromisoformat(row["end_date"]), visible_end)
            d = start
            while d <= end:
                current_type = self._types.get(d)
                has_half_manual = d in self._half_day_statuses
                if current_type in ("wioe", "public_holiday"):
                    d += timedelta(days=1)
                    continue
                if current_type in ("wio", "wfh") and not has_half_manual:
                    d += timedelta(days=1)
                    continue
                if not has_half_manual:
                    self._types[d] = "leave"
                self._leave_type_ids.setdefault(d, row["leave_type_id"])
                if row["is_half_day"]:
                    segments = self._half_day_leave_type_ids.setdefault(d, [])
                    if len(segments) < 2:
                        segments.append(row["leave_type_id"])
                    self._half_days.add(d)
                d += timedelta(days=1)

        # Cache leave type colors
        cur.execute("SELECT id, color FROM leave_types")
        self._leave_colors = {row["id"]: row["color"] for row in cur.fetchall()}

        conn.close()

    def get_type(self, dt: date) -> str:
        return self._types.get(dt, "weekend" if dt.weekday() >= 5 else "workday")

    def get_color(self, dt: date) -> str:
        t = self.get_type(dt)
        if t == "leave":
            lt_id = self._leave_type_ids.get(dt)
            if lt_id and lt_id in self._leave_colors:
                return self._leave_colors[lt_id]
        return TYPE_COLORS.get(t, "#FFFFFF")

    def get_text_color(self, dt: date) -> str:
        return TYPE_TEXT_COLORS.get(self.get_type(dt), "#212529")

    def is_today(self, dt: date) -> bool:
        return dt == date.today()

    def is_manual(self, dt: date) -> bool:
        return self.get_type(dt) in ("wio", "wfh")

    def is_half_day(self, dt: date) -> bool:
        return (
            dt in self._half_days
            or dt in self._half_day_leave_type_ids
            or dt in self._half_day_statuses
        )

    def get_half_day_colors(self, dt: date) -> list[str]:
        colors: list[str] = []
        status = self._half_day_statuses.get(dt)
        if status:
            colors.append(TYPE_COLORS.get(status, self.get_color(dt)))
        type_ids = self._half_day_leave_type_ids.get(dt)
        if type_ids:
            colors.extend(
                self._leave_colors.get(type_id, TYPE_COLORS["leave"])
                for type_id in type_ids
            )
        if not colors and dt in self._half_days:
            colors.append(self.get_color(dt))
        return colors[:2]
