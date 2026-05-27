"""WiFi rule configuration and matching helpers."""

from __future__ import annotations

import json
import re
import subprocess
from typing import Any

from super_calender.database.connection import get_connection
from super_calender.utils.config import AppConfig


MATCH_MODES = ("exact", "prefix", "suffix", "contains", "regex")
DEFAULT_DAILY_HOURS_THRESHOLD = 4.0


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
