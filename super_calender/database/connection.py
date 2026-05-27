import sqlite3
import os
from pathlib import Path

DB_DIR = Path(os.environ.get("SUPERCALENDER_DATA", str(Path.home() / "SuperCalenderData")))
DB_FILE = "supercalender.db"


def ensure_data_dir() -> Path:
    DB_DIR.mkdir(parents=True, exist_ok=True)
    return DB_DIR


def get_db_path() -> Path:
    ensure_data_dir()
    return DB_DIR / DB_FILE


def get_connection() -> sqlite3.Connection:
    db_path = get_db_path()
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    return conn
