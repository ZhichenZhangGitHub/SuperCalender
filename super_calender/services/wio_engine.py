"""WIO compliance calculation engine.

Computes WIO rate, status (green/yellow/red), and monthly trends
from the day_types table and app_config.
"""

from __future__ import annotations

import calendar as cal_mod
from dataclasses import dataclass
from datetime import date, timedelta

from super_calender.database.connection import get_connection
from super_calender.utils.i18n import I18n


@dataclass
class WioResult:
    start_date: date
    end_date: date
    base_days: float       # total days counted for WIO
    actual_days: float     # days marked WIO (in-office)
    rate: float            # actual / base * 100 (0 if base is 0)
    target_rate: float     # configured target rate percentage
    min_required: float    # minimum office days required
    status: str            # 'green' | 'yellow' | 'red'
    remaining_needed: float
    remaining_workdays: float


@dataclass
class DailyStatus:
    date: date
    status: str            # 'wio'|'wfh'|'leave'|'wioe'|'public_holiday'|'weekend'|'workday'|'absent'
    label: str             # display label
    note: str              # leave type name or reason


@dataclass
class LeaveSegment:
    leave_type_id: int
    name: str
    amount: float
    affects_wio: bool


TARGET_RATE_KEYS = {
    "weekly": "wio_target_rate_weekly",
    "monthly": "wio_target_rate_monthly",
    "yearly": "wio_target_rate_yearly",
}


def _target_rate_key(period: str, start: date | None = None) -> str:
    base = TARGET_RATE_KEYS.get(period, TARGET_RATE_KEYS["monthly"])
    if start is None:
        return base
    return f"{base}_{start.isoformat()}"


def get_wio_target_rate(period: str, start: date | None = None) -> float:
    key = _target_rate_key(period, start)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT value FROM app_config WHERE key=?", (key,))
    row = cur.fetchone()
    if row is None and start is not None:
        cur.execute("SELECT value FROM app_config WHERE key=?", (_target_rate_key(period),))
        row = cur.fetchone()
    conn.close()
    return float(row["value"]) if row else 40.0


def set_wio_target_rate(period: str, rate: float, start: date | None = None) -> None:
    key = _target_rate_key(period, start)
    value = str(max(0.0, min(100.0, rate)))
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT OR REPLACE INTO app_config (key, value) VALUES (?, ?)",
        (key, value),
    )
    conn.commit()
    conn.close()


def calculate_wio(start: date, end: date, period: str = "monthly") -> WioResult:
    """Calculate WIO compliance for a date range."""
    day_data, leaves_by_date, leave_types = _load_period_data(start, end)
    target_rate = get_wio_target_rate(period, start)

    # Calculate
    base_days = 0.0
    actual_days = 0.0

    d = start
    while d <= end:
        is_weekend = d.weekday() >= 5
        info = day_data.get(d, {})
        day_type = info.get("type", "weekend" if is_weekend else "workday")

        if is_weekend and day_type not in ("workday", "wio", "wfh", "leave"):
            # Natural weekend (not workday override)
            d += timedelta(days=1)
            continue

        if day_type == "wioe":
            d += timedelta(days=1)
            continue

        if day_type == "public_holiday":
            d += timedelta(days=1)
            continue

        segments = (
            _leave_segments_for_day(d, info, leaves_by_date, leave_types)
            if day_type == "leave" or d in leaves_by_date
            else []
        )

        if day_type in ("wio", "wfh"):
            day_base = _base_days_after_leave(segments) if segments else 1.0
            base_days += day_base
            if day_type == "wio":
                actual_days += min(_manual_attendance_amount(info), day_base)
            d += timedelta(days=1)
            continue

        if segments:
            base_days += _base_days_after_leave(segments)
            d += timedelta(days=1)
            continue

        # workday, wfh, absent → count as base but not actual
        base_days += 1.0
        d += timedelta(days=1)

    # Rate
    rate = (actual_days / base_days * 100.0) if base_days > 0 else 100.0
    min_required = base_days * target_rate / 100.0
    remaining_needed = max(0, min_required - actual_days)

    # Remaining workdays in the period
    remaining_workdays = 0.0
    d = max(date.today(), start)
    if d <= end:
        while d <= end:
            is_weekend = d.weekday() >= 5
            info = day_data.get(d, {})
            day_type = info.get("type", "weekend" if is_weekend else "workday")
            if is_weekend and day_type not in ("workday", "wio", "wfh", "leave"):
                d += timedelta(days=1)
                continue
            if day_type in ("wioe", "public_holiday"):
                d += timedelta(days=1)
                continue
            segments = (
                _leave_segments_for_day(d, info, leaves_by_date, leave_types)
                if day_type == "leave" or d in leaves_by_date
                else []
            )
            if day_type in ("wio", "wfh"):
                remaining_workdays += _base_days_after_leave(segments) if segments else 1.0
            elif segments:
                remaining_workdays += _base_days_after_leave(segments)
            else:
                remaining_workdays += 1.0
            d += timedelta(days=1)

    # Status
    if actual_days >= min_required:
        status = "green"
    elif remaining_needed <= remaining_workdays:
        status = "yellow"
    else:
        status = "red"

    return WioResult(
        start_date=start,
        end_date=end,
        base_days=base_days,
        actual_days=actual_days,
        rate=rate,
        target_rate=target_rate,
        min_required=min_required,
        status=status,
        remaining_needed=remaining_needed,
        remaining_workdays=remaining_workdays,
    )


def get_monthly_trends(year: int) -> list[WioResult]:
    """Get WIO results for each month of a year."""
    results = []
    for month in range(1, 13):
        start = date(year, month, 1)
        last_day = cal_mod.monthrange(year, month)[1]
        end = date(year, month, last_day)
        results.append(calculate_wio(start, end, "monthly"))
    return results


def get_daily_statuses(start: date, end: date) -> list[DailyStatus]:
    """Get daily status for the date range, for the detail table."""
    day_data, leaves_by_date, leave_types = _load_period_data(start, end)

    statuses = []
    d = start
    while d <= end:
        info = day_data.get(d, {})
        day_type = info.get("type", "weekend" if d.weekday() >= 5 else "workday")

        # Labels
        label_map = {
            "wio": "WIO",
            "wfh": "WFH",
            "leave": "Leave",
            "wioe": "WIOE",
            "public_holiday": "PH",
            "weekend": "Weekend",
            "workday": "Workday",
        }

        note = ""
        segments = []
        if day_type == "leave" or d in leaves_by_date:
            segments = _leave_segments_for_day(d, info, leaves_by_date, leave_types)
            if segments and day_type not in ("wio", "wfh", "wioe", "public_holiday"):
                day_type = "leave"
            if segments:
                note = _format_leave_note(segments)

        label = label_map.get(day_type, day_type)
        if day_type == "wio" and info.get("is_half_day"):
            label = I18n.t("attendance.label_half_wio")
        elif day_type == "wfh" and info.get("is_half_day"):
            label = I18n.t("attendance.label_half_wfh")

        statuses.append(DailyStatus(
            date=d,
            status=day_type,
            label=label,
            note=note,
        ))
        d += timedelta(days=1)

    return statuses


def _load_period_data(
    start: date,
    end: date,
) -> tuple[dict[date, dict], dict[date, list[LeaveSegment]], dict[int, tuple[str, bool]]]:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT id, name, affects_wio FROM leave_types")
    leave_types = {
        row["id"]: (row["name"], bool(row["affects_wio"]))
        for row in cur.fetchall()
    }

    cur.execute(
        "SELECT date, type, leave_type_id, is_half_day FROM day_types WHERE date BETWEEN ? AND ?",
        (start.isoformat(), end.isoformat()),
    )
    day_data = {}
    for row in cur.fetchall():
        day_data[date.fromisoformat(row["date"])] = {
            "type": row["type"],
            "leave_type_id": row["leave_type_id"],
            "is_half_day": row["is_half_day"],
        }

    cur.execute(
        """SELECT lr.start_date, lr.end_date, lr.leave_type_id, lr.is_half_day,
                  lt.name, lt.affects_wio
           FROM leave_records lr
           JOIN leave_types lt ON lr.leave_type_id = lt.id
           WHERE lr.start_date <= ? AND lr.end_date >= ?
           ORDER BY lr.id""",
        (end.isoformat(), start.isoformat()),
    )
    leaves_by_date: dict[date, list[LeaveSegment]] = {}
    for row in cur.fetchall():
        d = max(date.fromisoformat(row["start_date"]), start)
        leave_end = min(date.fromisoformat(row["end_date"]), end)
        amount = 0.5 if row["is_half_day"] else 1.0
        while d <= leave_end:
            leaves_by_date.setdefault(d, []).append(
                LeaveSegment(
                    leave_type_id=row["leave_type_id"],
                    name=row["name"],
                    amount=amount,
                    affects_wio=bool(row["affects_wio"]),
                )
            )
            d += timedelta(days=1)

    conn.close()
    return day_data, leaves_by_date, leave_types


def _leave_segments_for_day(
    dt: date,
    day_info: dict,
    leaves_by_date: dict[date, list[LeaveSegment]],
    leave_types: dict[int, tuple[str, bool]],
) -> list[LeaveSegment]:
    segments = leaves_by_date.get(dt)
    if segments:
        return segments

    leave_type_id = day_info.get("leave_type_id")
    if not leave_type_id or leave_type_id not in leave_types:
        return []

    name, affects_wio = leave_types[leave_type_id]
    return [
        LeaveSegment(
            leave_type_id=leave_type_id,
            name=name,
            amount=0.5 if day_info.get("is_half_day") else 1.0,
            affects_wio=affects_wio,
        )
    ]


def _base_days_after_leave(segments: list[LeaveSegment]) -> float:
    real_leave_days = min(sum(seg.amount for seg in segments if seg.affects_wio), 1.0)
    return max(0.0, 1.0 - real_leave_days)


def _manual_attendance_amount(day_info: dict) -> float:
    return 0.5 if day_info.get("is_half_day") else 1.0


def _format_leave_note(segments: list[LeaveSegment]) -> str:
    unit = I18n.t("leave.days_unit")
    return " / ".join(
        f"{seg.name} {_format_days(seg.amount)}{unit}"
        for seg in segments
    )


def _format_days(value: float) -> str:
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"
