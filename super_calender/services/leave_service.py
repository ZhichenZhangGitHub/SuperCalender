"""Business logic for leave types, records, balances, and day type management."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from super_calender.database.connection import get_connection


# ── Data classes ────────────────────────────────────────────────────

@dataclass
class LeaveTypeData:
    id: int | None = None
    name: str = ""
    default_days: float | None = None
    color: str = "#4CAF50"
    carry_over: bool = False
    carry_max: float = 0.0
    affects_wio: bool = True
    is_public_holiday: bool = False
    sort_order: int = 0
    is_builtin: bool = False


@dataclass
class LeaveRecordData:
    id: int | None = None
    leave_type_id: int = 0
    leave_type_name: str = ""
    start_date: str = ""
    end_date: str = ""
    total_days: float = 1.0
    is_half_day: bool = False
    reason: str = ""
    created_at: str = ""


@dataclass
class LeaveBalanceData:
    id: int | None = None
    leave_type_id: int = 0
    year: int = 0
    total_days: float = 0.0
    used_days: float = 0.0
    carried_days: float = 0.0


# ── Day type (single source of truth for calendar rendering) ────────

def set_day_type(
    dt: date,
    day_type: str,
    leave_type_id: int | None = None,
    is_half_day: bool = False,
    reason: str = "",
) -> None:
    """Set the type for a date. Single row per date → natural mutual exclusion."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO day_types (date, type, leave_type_id, is_half_day, reason)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(date) DO UPDATE SET type=?, leave_type_id=?, is_half_day=?, reason=?""",
        (
            dt.isoformat(), day_type, leave_type_id, int(is_half_day), reason or "",
            day_type, leave_type_id, int(is_half_day), reason or "",
        ),
    )
    conn.commit()
    conn.close()


def clear_day_type(dt: date) -> None:
    """Remove override, reverting to default weekday/weekend."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM day_types WHERE date=?", (dt.isoformat(),))
    conn.commit()
    conn.close()


def get_manual_attendance_amount(dt: date) -> float:
    """Return manual WIO/WFH amount for a date: 0, 0.5, or 1."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT type, is_half_day FROM day_types WHERE date=?",
        (dt.isoformat(),),
    )
    row = cur.fetchone()
    conn.close()
    if not row or row["type"] not in ("wio", "wfh"):
        return 0.0
    return 0.5 if row["is_half_day"] else 1.0


# ── Leave Type CRUD ─────────────────────────────────────────────────

def get_all_leave_types() -> list[LeaveTypeData]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM leave_types ORDER BY sort_order, id")
    rows = cur.fetchall()
    conn.close()
    return [_row_to_leave_type(r) for r in rows]


def get_leave_type(type_id: int) -> LeaveTypeData | None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM leave_types WHERE id = ?", (type_id,))
    row = cur.fetchone()
    conn.close()
    return _row_to_leave_type(row) if row else None


def create_leave_type(data: LeaveTypeData) -> int:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO leave_types
           (name, default_days, color, carry_over, carry_max,
            affects_wio, is_public_holiday, sort_order, is_builtin)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (data.name, data.default_days, data.color, int(data.carry_over),
         data.carry_max, int(data.affects_wio), int(data.is_public_holiday),
         data.sort_order, 0),
    )
    conn.commit()
    type_id = cur.lastrowid
    conn.close()
    return type_id


def update_leave_type(data: LeaveTypeData) -> None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """UPDATE leave_types SET
           name=?, default_days=?, color=?, carry_over=?, carry_max=?,
           affects_wio=?, is_public_holiday=?, sort_order=? WHERE id=?""",
        (data.name, data.default_days, data.color, int(data.carry_over),
         data.carry_max, int(data.affects_wio), int(data.is_public_holiday),
         data.sort_order, data.id),
    )
    conn.commit()
    conn.close()


def delete_leave_type(type_id: int) -> bool:
    """Delete a leave type and its related data."""
    lt = get_leave_type(type_id)
    if lt is None:
        return False
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM leave_balances WHERE leave_type_id = ?", (type_id,))
    cur.execute("DELETE FROM leave_records WHERE leave_type_id = ?", (type_id,))
    # Clear day_types entries for this leave type
    cur.execute("DELETE FROM day_types WHERE leave_type_id = ?", (type_id,))
    cur.execute("DELETE FROM leave_types WHERE id = ?", (type_id,))
    conn.commit()
    conn.close()
    return True


# ── Leave Balance ───────────────────────────────────────────────────

def ensure_balance(leave_type_id: int, year: int) -> LeaveBalanceData:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM leave_balances WHERE leave_type_id=? AND year=?",
        (leave_type_id, year),
    )
    row = cur.fetchone()
    if row:
        conn.close()
        return _row_to_balance(row)
    cur.execute("SELECT default_days FROM leave_types WHERE id=?", (leave_type_id,))
    lt_row = cur.fetchone()
    default_days = lt_row["default_days"] if lt_row else 0
    cur.execute(
        """INSERT INTO leave_balances (leave_type_id, year, total_days, used_days, carried_days)
           VALUES (?, ?, ?, 0, 0)""",
        (leave_type_id, year, default_days or 0),
    )
    conn.commit()
    balance_id = cur.lastrowid
    conn.close()
    return LeaveBalanceData(id=balance_id, leave_type_id=leave_type_id, year=year, total_days=default_days or 0)


def get_balance(leave_type_id: int, year: int) -> LeaveBalanceData:
    return ensure_balance(leave_type_id, year)


def update_balance_used(leave_type_id: int, year: int, delta: float) -> None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """UPDATE leave_balances SET used_days = used_days + ?,
           updated_at = datetime('now','localtime')
           WHERE leave_type_id=? AND year=?""",
        (delta, leave_type_id, year),
    )
    conn.commit()
    conn.close()


def update_balance_total(leave_type_id: int, year: int, total_days: float) -> None:
    ensure_balance(leave_type_id, year)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """UPDATE leave_balances SET total_days = ?,
           updated_at = datetime('now','localtime')
           WHERE leave_type_id=? AND year=?""",
        (total_days, leave_type_id, year),
    )
    conn.commit()
    conn.close()


# ── Leave Record CRUD (for balance tracking, not calendar rendering) ─

def get_leave_records(year: int | None = None, month: int | None = None) -> list[LeaveRecordData]:
    conn = get_connection()
    cur = conn.cursor()
    query = """SELECT lr.*, lt.name as leave_type_name
               FROM leave_records lr JOIN leave_types lt ON lr.leave_type_id = lt.id"""
    params: list[Any] = []
    conditions = []
    if year is not None:
        conditions.append("strftime('%Y', lr.start_date) = ?")
        params.append(str(year))
    if month is not None and year is not None:
        conditions.append("strftime('%m', lr.start_date) = ?")
        params.append(f"{month:02d}")
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY lr.start_date DESC"
    cur.execute(query, params)
    rows = cur.fetchall()
    conn.close()
    return [_row_to_leave_record(r) for r in rows]


def get_leave_records_on_date(dt: date) -> list[LeaveRecordData]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT lr.*, lt.name as leave_type_name
           FROM leave_records lr JOIN leave_types lt ON lr.leave_type_id = lt.id
           WHERE lr.start_date<=? AND lr.end_date>=?
           ORDER BY lr.id""",
        (dt.isoformat(), dt.isoformat()),
    )
    rows = cur.fetchall()
    conn.close()
    return [_row_to_leave_record(r) for r in rows]


def create_leave_record(data: LeaveRecordData) -> int:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO leave_records
           (leave_type_id, start_date, end_date, total_days, is_half_day, reason)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (data.leave_type_id, data.start_date, data.end_date, data.total_days,
         int(data.is_half_day), data.reason or ""),
    )
    record_id = cur.lastrowid
    conn.commit()
    conn.close()
    leave_year = date.fromisoformat(data.start_date).year
    update_balance_used(data.leave_type_id, leave_year, data.total_days)
    _sync_day_type_from_leave_records(date.fromisoformat(data.start_date))
    return record_id


def delete_leave_record(record_id: int) -> bool:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM leave_records WHERE id=?", (record_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return False
    total_days = row["total_days"]
    leave_type_id = row["leave_type_id"]
    leave_year = date.fromisoformat(row["start_date"]).year
    cur.execute("DELETE FROM leave_records WHERE id=?", (record_id,))
    conn.commit()
    conn.close()
    update_balance_used(leave_type_id, leave_year, -total_days)
    _sync_day_type_from_leave_records(date.fromisoformat(row["start_date"]))
    return True


# ── Toggle functions (all use day_types as single source of truth) ──

def toggle_leave_for_date(leave_type_id: int, dt: date) -> bool:
    """Toggle a 1-day leave. Returns True=created, False=removed."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT type, leave_type_id FROM day_types WHERE date=?",
        (dt.isoformat(),),
    )
    row = cur.fetchone()
    if row and row["type"] == "leave" and row["leave_type_id"] == leave_type_id:
        # Toggle off: delete day_type + delete leave record
        cur.execute("DELETE FROM day_types WHERE date=?", (dt.isoformat(),))
        conn.commit()
        conn.close()
        _delete_leave_records_on_date(dt)
        return False
    conn.close()

    # Toggle on: set day_type + replace leave records
    set_day_type(dt, "leave", leave_type_id)
    _delete_leave_records_on_date(dt)
    create_leave_record(LeaveRecordData(
        leave_type_id=leave_type_id,
        start_date=dt.isoformat(), end_date=dt.isoformat(),
        total_days=1.0, is_half_day=False,
    ))
    return True


def toggle_wioe(dt: date) -> bool:
    """Toggle WIOE. Returns True=added, False=removed."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT type FROM day_types WHERE date=?", (dt.isoformat(),))
    row = cur.fetchone()
    if row and row["type"] == "wioe":
        cur.execute("DELETE FROM day_types WHERE date=?", (dt.isoformat(),))
        conn.commit()
        conn.close()
        return False
    conn.close()
    set_day_type(dt, "wioe")
    return True


def toggle_public_holiday(dt: date) -> bool:
    """Toggle public holiday. Returns True=added, False=removed."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT type FROM day_types WHERE date=?", (dt.isoformat(),))
    row = cur.fetchone()
    if row and row["type"] == "public_holiday":
        cur.execute("DELETE FROM day_types WHERE date=?", (dt.isoformat(),))
        conn.commit()
        conn.close()
        return False
    conn.close()
    set_day_type(dt, "public_holiday")
    return True


def toggle_workday_override(dt: date) -> bool:
    """Toggle workday/weekend override. Returns True=now workday, False=now weekend."""
    is_natural_weekend = dt.weekday() >= 5
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT type FROM day_types WHERE date=?", (dt.isoformat(),))
    row = cur.fetchone()

    if is_natural_weekend:
        # Natural weekend: toggle between 'workday' (override) and default (delete)
        if row and row["type"] == "workday":
            cur.execute("DELETE FROM day_types WHERE date=?", (dt.isoformat(),))
            conn.commit()
            conn.close()
            return False
        conn.close()
        set_day_type(dt, "workday")
        return True
    else:
        # Natural workday: toggle between 'weekend' (override) and default (delete)
        if row and row["type"] == "weekend":
            cur.execute("DELETE FROM day_types WHERE date=?", (dt.isoformat(),))
            conn.commit()
            conn.close()
            return False
        conn.close()
        set_day_type(dt, "weekend")
        return True


def set_manual_attendance(dt: date, status: str, is_half_day: bool = False) -> bool:
    """Set manual WIO or WFH.

    Full-day manual attendance replaces leave records. Half-day attendance can
    coexist with one half-day leave record on the same date.
    """
    if status not in ("wio", "wfh"):
        raise ValueError(f"Unsupported manual attendance status: {status}")

    if is_half_day:
        if _leave_amount_on_date(dt) >= 1.0:
            return False
        set_day_type(dt, status, is_half_day=True)
        _upsert_manual_attendance_record(dt, status)
        return True

    _delete_leave_records_on_date(dt)
    set_day_type(dt, status)
    _upsert_manual_attendance_record(dt, status)
    return True


def clear_manual_attendance(dt: date) -> bool:
    """Clear only the manual WIO/WFH mark, preserving leave records if present."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT type FROM day_types WHERE date=?", (dt.isoformat(),))
    row = cur.fetchone()
    if not row or row["type"] not in ("wio", "wfh"):
        conn.close()
        return False

    cur.execute("DELETE FROM day_types WHERE date=?", (dt.isoformat(),))
    conn.commit()
    conn.close()
    _sync_day_type_from_leave_records(dt)
    _clear_manual_attendance_record(dt)
    return True


def clear_all_for_date(dt: date) -> None:
    """Remove all overrides for a date (revert to default weekday/weekend)."""
    _delete_leave_records_on_date(dt)
    clear_day_type(dt)
    _clear_attendance_record_flags(dt)


# ── Helpers ─────────────────────────────────────────────────────────

def _delete_leave_records_on_date(dt: date) -> None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id FROM leave_records WHERE start_date<=? AND end_date>=?",
        (dt.isoformat(), dt.isoformat()),
    )
    ids = [r["id"] for r in cur.fetchall()]
    conn.close()
    for rid in ids:
        delete_leave_record(rid)


def _leave_amount_on_date(dt: date) -> float:
    records = get_leave_records_on_date(dt)
    return min(sum(0.5 if rec.is_half_day else 1.0 for rec in records), 1.0)


def _upsert_manual_attendance_record(dt: date, status: str) -> None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO attendance_records (date, status, is_auto, is_manual, note)
           VALUES (?, ?, 0, 1, ?)
           ON CONFLICT(date) DO UPDATE SET
             status=excluded.status,
             is_auto=0,
             is_manual=1,
             note=excluded.note""",
        (dt.isoformat(), status, "Manual attendance"),
    )
    conn.commit()
    conn.close()


def _clear_manual_attendance_record(dt: date) -> None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """UPDATE attendance_records
           SET status='absent', is_manual=0, note=''
           WHERE date=? AND is_manual=1""",
        (dt.isoformat(),),
    )
    conn.commit()
    conn.close()


def _clear_attendance_record_flags(dt: date) -> None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """UPDATE attendance_records
           SET status='absent', is_auto=0, is_manual=0, note=''
           WHERE date=?""",
        (dt.isoformat(),),
    )
    conn.commit()
    conn.close()


def _get_manual_half_status(dt: date) -> str | None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT type FROM day_types
           WHERE date=? AND type IN ('wio', 'wfh') AND is_half_day=1""",
        (dt.isoformat(),),
    )
    row = cur.fetchone()
    conn.close()
    return row["type"] if row else None


def _sync_day_type_from_leave_records(dt: date) -> None:
    records = get_leave_records_on_date(dt)
    manual_half_status = _get_manual_half_status(dt)
    if not records:
        if manual_half_status is None:
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("DELETE FROM day_types WHERE date=? AND type='leave'", (dt.isoformat(),))
            conn.commit()
            conn.close()
        return

    full_day = next((rec for rec in records if not rec.is_half_day), None)
    if full_day:
        set_day_type(dt, "leave", full_day.leave_type_id, is_half_day=False, reason=full_day.reason)
        return

    if manual_half_status is not None:
        return

    first_half = records[0]
    reason = " / ".join(rec.reason for rec in records if rec.reason)
    set_day_type(dt, "leave", first_half.leave_type_id, is_half_day=True, reason=reason)


def _row_to_leave_type(row: Any) -> LeaveTypeData:
    return LeaveTypeData(
        id=row["id"], name=row["name"], default_days=row["default_days"],
        color=row["color"], carry_over=bool(row["carry_over"]),
        carry_max=row["carry_max"], affects_wio=bool(row["affects_wio"]),
        is_public_holiday=bool(row["is_public_holiday"]),
        sort_order=row["sort_order"], is_builtin=bool(row["is_builtin"]),
    )


def _row_to_leave_record(row: Any) -> LeaveRecordData:
    return LeaveRecordData(
        id=row["id"], leave_type_id=row["leave_type_id"],
        leave_type_name=row["leave_type_name"],
        start_date=row["start_date"], end_date=row["end_date"],
        total_days=row["total_days"], is_half_day=bool(row["is_half_day"]),
        reason=row["reason"] or "", created_at=row["created_at"],
    )


def _row_to_balance(row: Any) -> LeaveBalanceData:
    return LeaveBalanceData(
        id=row["id"], leave_type_id=row["leave_type_id"], year=row["year"],
        total_days=row["total_days"], used_days=row["used_days"],
        carried_days=row["carried_days"],
    )
