"""WiFi rule configuration and matching helpers."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from datetime import date
from typing import Any

from super_calender.database.connection import get_connection
from super_calender.utils.config import AppConfig


MATCH_MODES = ("exact", "prefix", "suffix", "contains", "regex")
DEFAULT_DAILY_HOURS_THRESHOLD = 4.0


@dataclass(frozen=True)
class WifiPollResult:
    ssid: str | None
    matched: bool
    total_minutes: float
    threshold_minutes: float
    attendance_marked: bool
    attendance_changed: bool

    @property
    def total_hours(self) -> float:
        return self.total_minutes / 60.0


def load_wifi_rules(config: AppConfig | None = None) -> list[dict[str, str]]:
    value = _get_config_value("wifi_rules", "[]", config)
    rules = _loads_json(value, [])
    if not isinstance(rules, list):
        return []
    return [_normalize_rule(rule) for rule in rules if _normalize_rule(rule)]


def save_wifi_rules(rules: list[dict[str, str]], config: AppConfig | None = None) -> None:
    normalized = [_normalize_rule(rule) for rule in rules if _normalize_rule(rule)]
    value = json.dumps(normalized, ensure_ascii=False)
    _set_config_value("wifi_rules", value, config)


def get_daily_hours_threshold(config: AppConfig | None = None) -> float:
    value = _get_config_value("wio_daily_hours_threshold", str(DEFAULT_DAILY_HOURS_THRESHOLD), config)
    try:
        return float(value)
    except (TypeError, ValueError):
        return DEFAULT_DAILY_HOURS_THRESHOLD


def set_daily_hours_threshold(hours: float, config: AppConfig | None = None) -> None:
    value = str(max(0.0, min(24.0, hours)))
    _set_config_value("wio_daily_hours_threshold", value, config)


def get_current_ssid() -> str | None:
    """Return the current WiFi SSID on Windows using netsh, or None."""
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True,
            text=True,
            timeout=4,
            errors="ignore",
            creationflags=creationflags,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    for line in result.stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("SSID") and not stripped.startswith("BSSID") and ":" in stripped:
            ssid = stripped.split(":", 1)[1].strip()
            if ssid:
                return ssid
    return None


def match_wifi_rule(ssid: str | None, rule: dict[str, str]) -> bool:
    if not ssid:
        return False
    mode = rule.get("match_mode") or rule.get("mode") or "contains"
    pattern = rule.get("pattern", "")
    if not pattern:
        return False
    if mode == "exact":
        return ssid == pattern
    if mode == "prefix":
        return ssid.startswith(pattern)
    if mode == "suffix":
        return ssid.endswith(pattern)
    if mode == "regex":
        return re.fullmatch(pattern, ssid) is not None
    return pattern in ssid


def validate_wifi_rule(rule: dict[str, str]) -> str | None:
    mode = rule.get("match_mode") or rule.get("mode") or "contains"
    pattern = rule.get("pattern", "").strip()
    if mode not in MATCH_MODES:
        return "mode"
    if not pattern:
        return "pattern"
    if mode == "regex":
        try:
            re.compile(pattern)
        except re.error:
            return "regex"
    return None


def process_wifi_poll(elapsed_minutes: float = 0.0, config: AppConfig | None = None) -> WifiPollResult:
    """Poll current WiFi, accumulate matched minutes, and sync today's auto WIO mark."""
    today = date.today()
    ssid = get_current_ssid()
    rules = load_wifi_rules(config)
    matched = any(match_wifi_rule(ssid, rule) for rule in rules)

    if matched and ssid:
        total_minutes = add_wifi_minutes(today, ssid, elapsed_minutes)
    else:
        total_minutes = get_wifi_minutes(today)

    threshold_hours = get_daily_hours_threshold(config)
    state = sync_wifi_attendance(today, ssid if matched else None, threshold_hours)
    return WifiPollResult(
        ssid=ssid,
        matched=matched,
        total_minutes=total_minutes,
        threshold_minutes=max(0.0, threshold_hours * 60.0),
        attendance_marked=state["marked"],
        attendance_changed=state["changed"],
    )


def add_wifi_minutes(dt: date, ssid: str, minutes: float) -> float:
    """Add matched WiFi minutes for a date and return the new total."""
    delta = max(0.0, minutes)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO wifi_records (date, ssid, total_minutes)
           VALUES (?, ?, ?)
           ON CONFLICT(date) DO UPDATE SET
             ssid=excluded.ssid,
             total_minutes=wifi_records.total_minutes + excluded.total_minutes,
             updated_at=datetime('now','localtime')""",
        (dt.isoformat(), ssid, delta),
    )
    cur.execute("SELECT total_minutes FROM wifi_records WHERE date=?", (dt.isoformat(),))
    row = cur.fetchone()
    total = float(row["total_minutes"]) if row else 0.0
    _upsert_wifi_hours(cur, dt, total, ssid)
    conn.commit()
    conn.close()
    return total


def get_wifi_minutes(dt: date) -> float:
    record = _get_wifi_record(dt)
    return record["total_minutes"] if record else 0.0


def sync_wifi_attendance(
    dt: date,
    ssid: str | None = None,
    threshold_hours: float | None = None,
) -> dict[str, bool]:
    """Apply the automatic WFH/WIO mark for a date based on stored WiFi minutes."""
    record = _get_wifi_record(dt)
    total_minutes = record["total_minutes"] if record else 0.0
    record_ssid = record["ssid"] if record else ssid
    threshold = get_daily_hours_threshold() if threshold_hours is None else threshold_hours
    threshold_minutes = max(0.0, threshold * 60.0)

    has_wifi_evidence = record is not None or bool(ssid)
    reached_threshold = total_minutes >= threshold_minutes and has_wifi_evidence
    target_status = "wio" if reached_threshold else "wfh"
    return _apply_auto_attendance(dt, target_status, record_ssid or ssid or "", total_minutes)


def _normalize_rule(rule: Any) -> dict[str, str] | None:
    if not isinstance(rule, dict):
        return None
    mode = str(rule.get("match_mode") or rule.get("mode") or "contains")
    if mode not in MATCH_MODES:
        mode = "contains"
    pattern = str(rule.get("pattern") or "").strip()
    description = str(rule.get("description") or "").strip()
    if not pattern:
        return None
    return {
        "match_mode": mode,
        "pattern": pattern,
        "description": description,
    }


def _get_wifi_record(dt: date) -> dict[str, Any] | None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT ssid, total_minutes FROM wifi_records WHERE date=?", (dt.isoformat(),))
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    return {"ssid": row["ssid"], "total_minutes": float(row["total_minutes"])}


def _apply_auto_attendance(
    dt: date,
    status: str,
    ssid: str,
    total_minutes: float,
) -> dict[str, bool]:
    if status not in ("wio", "wfh"):
        raise ValueError(f"Unsupported automatic attendance status: {status}")

    conn = get_connection()
    cur = conn.cursor()
    day_key = dt.isoformat()

    attendance_row = _get_attendance_row(cur, dt)
    if attendance_row and attendance_row["is_manual"]:
        _upsert_wifi_hours(cur, dt, total_minutes, ssid)
        conn.commit()
        conn.close()
        return {"changed": False, "marked": False}

    cur.execute("SELECT type, is_half_day, leave_type_id FROM day_types WHERE date=?", (day_key,))
    day_row = cur.fetchone()
    day_type = day_row["type"] if day_row else None
    leave_amount = _leave_amount_on_date(cur, dt)

    if _auto_should_skip(dt, day_type, leave_amount, attendance_row):
        _upsert_wifi_hours(cur, dt, total_minutes, ssid)
        conn.commit()
        conn.close()
        return {"changed": False, "marked": False}

    is_half_day = 0.0 < leave_amount < 1.0
    was_same_mark = bool(
        day_row
        and day_type == status
        and bool(day_row["is_half_day"]) == is_half_day
        and attendance_row
        and attendance_row["is_auto"]
        and attendance_row["status"] == status
    )
    note = _auto_note(status, ssid)
    cur.execute(
        """INSERT INTO day_types (date, type, is_half_day, reason)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(date) DO UPDATE SET
             type=excluded.type,
             leave_type_id=NULL,
             is_half_day=excluded.is_half_day,
             reason=excluded.reason""",
        (day_key, status, int(is_half_day), note),
    )
    cur.execute(
        """INSERT INTO attendance_records (date, status, wifi_hours, is_auto, is_manual, note)
           VALUES (?, ?, ?, 1, 0, ?)
           ON CONFLICT(date) DO UPDATE SET
             status=excluded.status,
             wifi_hours=excluded.wifi_hours,
             is_auto=1,
             is_manual=0,
             note=excluded.note""",
        (day_key, status, total_minutes / 60.0, note),
    )
    conn.commit()
    conn.close()
    return {"changed": not was_same_mark, "marked": status == "wio"}


def _auto_should_skip(
    dt: date,
    day_type: str | None,
    leave_amount: float,
    attendance_row: Any,
) -> bool:
    if dt.weekday() >= 5:
        return True
    if leave_amount >= 1.0:
        return True
    if day_type is None:
        return False
    if day_type in ("wio", "wfh"):
        return not bool(attendance_row and attendance_row["is_auto"])
    if day_type == "leave":
        return not (0.0 < leave_amount < 1.0)
    return True


def _auto_note(status: str, ssid: str) -> str:
    if status == "wio":
        return f"Auto WiFi: {ssid}" if ssid else "Auto WiFi"
    return "Auto WFH"


def _get_attendance_row(cur: Any, dt: date) -> Any:
    cur.execute(
        "SELECT status, is_auto, is_manual FROM attendance_records WHERE date=?",
        (dt.isoformat(),),
    )
    return cur.fetchone()


def _upsert_wifi_hours(cur: Any, dt: date, total_minutes: float, ssid: str | None) -> None:
    cur.execute(
        """INSERT INTO attendance_records (date, status, wifi_hours, is_auto, is_manual, note)
           VALUES (?, 'absent', ?, 0, 0, ?)
           ON CONFLICT(date) DO UPDATE SET
             wifi_hours=excluded.wifi_hours,
             note=CASE
               WHEN attendance_records.is_auto=1 THEN attendance_records.note
               WHEN attendance_records.is_manual=1 THEN attendance_records.note
               ELSE excluded.note
             END""",
        (
            dt.isoformat(),
            total_minutes / 60.0,
            f"WiFi: {ssid}" if ssid else "",
        ),
    )


def _leave_amount_on_date(cur: Any, dt: date) -> float:
    records = _leave_records_on_date(cur, dt)
    return min(
        sum(0.5 if record["is_half_day"] else 1.0 for record in records),
        1.0,
    )


def _leave_records_on_date(cur: Any, dt: date) -> list[Any]:
    day_key = dt.isoformat()
    cur.execute(
        """SELECT leave_type_id, is_half_day, reason
           FROM leave_records
           WHERE start_date <= ? AND end_date >= ?
           ORDER BY id""",
        (day_key, day_key),
    )
    return list(cur.fetchall())


def _loads_json(value: Any, default: Any) -> Any:
    if isinstance(value, (list, dict)):
        return value
    if not isinstance(value, str) or not value.strip():
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


def _get_config_value(key: str, default: str, config: AppConfig | None = None) -> Any:
    if config is not None:
        value = config.get(key)
        if value is not None:
            return value

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT value FROM app_config WHERE key=?", (key,))
    row = cur.fetchone()
    conn.close()
    return row["value"] if row else default


def _set_config_value(key: str, value: str, config: AppConfig | None = None) -> None:
    if config is not None:
        config.set(key, value)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT OR REPLACE INTO app_config (key, value) VALUES (?, ?)",
        (key, value),
    )
    conn.commit()
    conn.close()
