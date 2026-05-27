from .connection import get_connection

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS leave_types (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE,
    default_days    REAL,
    color           TEXT    NOT NULL DEFAULT '#4CAF50',
    carry_over      INTEGER NOT NULL DEFAULT 0,
    carry_max       REAL    NOT NULL DEFAULT 0,
    affects_wio     INTEGER NOT NULL DEFAULT 1,
    is_public_holiday INTEGER NOT NULL DEFAULT 0,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    is_builtin      INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS leave_balances (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    leave_type_id   INTEGER NOT NULL,
    year            INTEGER NOT NULL,
    total_days      REAL    NOT NULL DEFAULT 0,
    used_days       REAL    NOT NULL DEFAULT 0,
    carried_days    REAL    NOT NULL DEFAULT 0,
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (leave_type_id) REFERENCES leave_types(id),
    UNIQUE(leave_type_id, year)
);

CREATE TABLE IF NOT EXISTS leave_records (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    leave_type_id   INTEGER NOT NULL,
    start_date      TEXT    NOT NULL,
    end_date        TEXT    NOT NULL,
    total_days      REAL    NOT NULL,
    is_half_day     INTEGER NOT NULL DEFAULT 0,
    reason          TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (leave_type_id) REFERENCES leave_types(id)
);

-- Single source of truth for any date's display type
CREATE TABLE IF NOT EXISTS day_types (
    date            TEXT PRIMARY KEY,
    type            TEXT    NOT NULL,   -- 'workday'|'weekend'|'leave'|'wio'|'wfh'|'wioe'|'public_holiday'
    leave_type_id   INTEGER,
    is_half_day     INTEGER DEFAULT 0,
    reason          TEXT,
    FOREIGN KEY (leave_type_id) REFERENCES leave_types(id)
);

-- Legacy tables kept for data integrity during migration, no longer used for rendering
CREATE TABLE IF NOT EXISTS wioe_dates (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    date    TEXT    NOT NULL UNIQUE,
    reason  TEXT
);

CREATE TABLE IF NOT EXISTS public_holidays (
    date TEXT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS workday_overrides (
    date TEXT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS wifi_records (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    date            TEXT    NOT NULL,
    ssid            TEXT    NOT NULL,
    total_minutes   REAL    NOT NULL DEFAULT 0,
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    UNIQUE(date)
);

CREATE TABLE IF NOT EXISTS attendance_records (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    date            TEXT    NOT NULL UNIQUE,
    status          TEXT    NOT NULL DEFAULT 'absent',
    leave_record_id INTEGER,
    wifi_hours      REAL    NOT NULL DEFAULT 0,
    is_auto         INTEGER NOT NULL DEFAULT 0,
    is_manual       INTEGER NOT NULL DEFAULT 0,
    note            TEXT,
    FOREIGN KEY (leave_record_id) REFERENCES leave_records(id)
);

CREATE TABLE IF NOT EXISTS app_config (
    key     TEXT PRIMARY KEY,
    value   TEXT NOT NULL
);
"""

BUILTIN_LEAVE_TYPES = [
    ("年假", 10,  "#4CAF50", 1, 5, 1, 0, 0, 1),
    ("事假", 5,   "#FF9800", 0, 0, 1, 0, 1, 1),
    ("病假", 5,   "#F44336", 0, 0, 1, 0, 2, 1),
]

BUILTIN_LEAVE_TYPES_SEEDED_KEY = "builtin_leave_types_seeded"

DEFAULT_CONFIG = {
    "language": "zh_CN",
    "wio_period": "monthly",
    "wio_min_office_days": "12",
    "wio_target_rate_weekly": "40",
    "wio_target_rate_monthly": "40",
    "wio_target_rate_yearly": "40",
    "wio_target_rate_sprint": "40",
    "wio_daily_hours_threshold": "4.0",
    "wifi_rules": "[]",
}


def _migrate(cursor) -> None:
    """Add columns/tables that may be missing, migrate old data to day_types."""
    # Ensure day_types table exists
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS day_types (
            date TEXT PRIMARY KEY,
            type TEXT NOT NULL,
            leave_type_id INTEGER,
            is_half_day INTEGER DEFAULT 0,
            reason TEXT
        )
    """)

    # Ensure legacy tables exist
    cursor.execute("CREATE TABLE IF NOT EXISTS public_holidays (date TEXT PRIMARY KEY)")
    cursor.execute("CREATE TABLE IF NOT EXISTS workday_overrides (date TEXT PRIMARY KEY)")

    existing_cols = {row[1] for row in cursor.execute("PRAGMA table_info(attendance_records)")}
    if "is_manual" not in existing_cols:
        cursor.execute("ALTER TABLE attendance_records ADD COLUMN is_manual INTEGER NOT NULL DEFAULT 0")

    # Migrate old data into day_types (only if day_types is empty)
    cursor.execute("SELECT COUNT(*) as cnt FROM day_types")
    if cursor.fetchone()["cnt"] == 0:
        _migrate_legacy_data(cursor)
    _sync_half_day_leave_types(cursor)


def _sync_half_day_leave_types(cursor) -> None:
    cursor.execute("""
        UPDATE day_types
        SET is_half_day = 1
        WHERE type = 'leave'
          AND EXISTS (
            SELECT 1
            FROM leave_records lr
            WHERE lr.is_half_day = 1
              AND lr.leave_type_id = day_types.leave_type_id
              AND lr.start_date <= day_types.date
              AND lr.end_date >= day_types.date
          )
    """)


def _migrate_legacy_data(cursor) -> None:
    """One-time migration: merge data from 5 legacy tables into day_types."""

    # Priority order: public_holiday > wio > wfh > wioe > leave > workday_override > default

    # 1. Workday overrides (调休) → flips default weekend/workday
    cursor.execute("SELECT date FROM workday_overrides")
    for row in cursor.fetchall():
        dt = row["date"]
        from datetime import date
        d = date.fromisoformat(dt)
        is_weekend = d.weekday() >= 5
        cursor.execute(
            "INSERT OR IGNORE INTO day_types (date, type) VALUES (?, ?)",
            (dt, "workday" if is_weekend else "weekend"),
        )

    # 2. Leave records → type='leave'
    cursor.execute("""
        SELECT lr.start_date, lr.end_date, lr.leave_type_id, lr.is_half_day, lr.reason
        FROM leave_records lr
    """)
    for row in cursor.fetchall():
        from datetime import date, timedelta
        d = date.fromisoformat(row["start_date"])
        end = date.fromisoformat(row["end_date"])
        while d <= end:
            cursor.execute(
                """INSERT OR REPLACE INTO day_types (date, type, leave_type_id, is_half_day, reason)
                   VALUES (?, 'leave', ?, ?, ?)""",
                (d.isoformat(), row["leave_type_id"], row["is_half_day"], row["reason"] or ""),
            )
            d += timedelta(days=1)

    # 3. WIOE dates → type='wioe' (overrides leave)
    cursor.execute("SELECT date FROM wioe_dates")
    for row in cursor.fetchall():
        cursor.execute(
            "INSERT OR REPLACE INTO day_types (date, type) VALUES (?, 'wioe')",
            (row["date"],),
        )

    # 4. Manual WIO/WFH → type='wio'/'wfh' (overrides leave/wioe)
    cursor.execute("SELECT date, status FROM attendance_records WHERE is_manual=1")
    for row in cursor.fetchall():
        cursor.execute(
            "INSERT OR REPLACE INTO day_types (date, type) VALUES (?, ?)",
            (row["date"], row["status"]),
        )

    # 5. Public holidays → type='public_holiday' (highest, overrides everything)
    cursor.execute("SELECT date FROM public_holidays")
    for row in cursor.fetchall():
        cursor.execute(
            "INSERT OR REPLACE INTO day_types (date, type) VALUES (?, 'public_holiday')",
            (row["date"],),
        )

    # 6. Clean up old public holiday leave type
    cursor.execute("SELECT id FROM leave_types WHERE is_public_holiday = 1")
    ph_rows = cursor.fetchall()
    if ph_rows:
        ph_type_id = ph_rows[0]["id"]
        cursor.execute("DELETE FROM leave_records WHERE leave_type_id = ?", (ph_type_id,))
        cursor.execute("DELETE FROM leave_balances WHERE leave_type_id = ?", (ph_type_id,))
        cursor.execute("DELETE FROM leave_types WHERE id = ?", (ph_type_id,))


def init_db() -> None:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.executescript(SCHEMA_SQL)

    _migrate(cursor)

    _seed_builtin_leave_types_once(cursor)

    cursor.executemany(
        "INSERT OR IGNORE INTO app_config (key, value) VALUES (?, ?)",
        DEFAULT_CONFIG.items(),
    )

    conn.commit()
    conn.close()


def _seed_builtin_leave_types_once(cursor) -> None:
    cursor.execute(
        "SELECT value FROM app_config WHERE key = ?",
        (BUILTIN_LEAVE_TYPES_SEEDED_KEY,),
    )
    if cursor.fetchone():
        return

    cursor.execute("SELECT COUNT(*) as cnt FROM app_config")
    has_existing_config = cursor.fetchone()["cnt"] > 0

    if not has_existing_config:
        cursor.executemany(
            """INSERT OR IGNORE INTO leave_types
               (name, default_days, color, carry_over, carry_max, affects_wio,
                is_public_holiday, sort_order, is_builtin)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            BUILTIN_LEAVE_TYPES,
        )

    cursor.execute(
        "INSERT OR REPLACE INTO app_config (key, value) VALUES (?, '1')",
        (BUILTIN_LEAVE_TYPES_SEEDED_KEY,),
    )
