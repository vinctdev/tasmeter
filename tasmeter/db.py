"""SQLite storage for meter readings."""

import sqlite3
from contextlib import closing
from datetime import datetime
from urllib.parse import quote

# Timestamps are stored as local time text, so they sort and compare as strings.
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

SCHEMA = """
CREATE TABLE IF NOT EXISTS measurements (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    received_at      TEXT NOT NULL,
    device_time      TEXT,
    energy_total_kwh REAL NOT NULL,
    power_w          REAL NOT NULL,
    meter_id         TEXT
);
CREATE INDEX IF NOT EXISTS idx_measurements_received_at ON measurements (received_at);
"""


def connect(path: str, readonly: bool = False) -> sqlite3.Connection:
    if readonly:
        conn = sqlite3.connect(f"file:{quote(path)}?mode=ro", uri=True)
    else:
        conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init(path: str) -> None:
    with closing(connect(path)) as conn:
        conn.executescript(SCHEMA)


def insert(
    conn: sqlite3.Connection,
    received_at: datetime,
    device_time: str,
    energy_total_kwh: float,
    power_w: float,
    meter_id: str,
) -> None:
    with conn:
        conn.execute(
            "INSERT INTO measurements (received_at, device_time, energy_total_kwh, power_w, meter_id)"
            " VALUES (?, ?, ?, ?, ?)",
            (received_at.strftime(TIME_FORMAT), device_time, energy_total_kwh, power_w, meter_id),
        )
