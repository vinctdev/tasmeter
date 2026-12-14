"""Web dashboard that reads meter readings from SQLite (read-only)."""

import logging
import sqlite3
from contextlib import closing
from datetime import date, datetime, time, timedelta

from flask import Flask, render_template

from tasmeter import config, db

STALE_AFTER = timedelta(minutes=15)

log = logging.getLogger("tasmeter.web")


def _ts(moment: datetime) -> str:
    return moment.strftime(db.TIME_FORMAT)


def _counter_before(conn: sqlite3.Connection, moment: datetime) -> float | None:
    row = conn.execute(
        "SELECT energy_total_kwh FROM measurements WHERE received_at < ?"
        " ORDER BY received_at DESC LIMIT 1",
        (_ts(moment),),
    ).fetchone()
    return row[0] if row else None


def _first_counter_between(conn: sqlite3.Connection, start: datetime, end: datetime) -> float | None:
    row = conn.execute(
        "SELECT energy_total_kwh FROM measurements WHERE received_at >= ? AND received_at < ?"
        " ORDER BY received_at ASC LIMIT 1",
        (_ts(start), _ts(end)),
    ).fetchone()
    return row[0] if row else None


def consumption(conn: sqlite3.Connection, start: datetime, end: datetime) -> float | None:
    """Energy used in [start, end) in kWh, or None if there is no usable data.

    Uses the last meter reading before each boundary. If recording started
    inside the period, the first reading of the period is the start value.
    """
    first = _counter_before(conn, start)
    if first is None:
        first = _first_counter_between(conn, start, end)
    last = _counter_before(conn, end)
    if first is None or last is None or last < first:
        return None
    return round(last - first, 2)


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time.min)


def _month_start(day: date, months_back: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 - months_back, 12)
    return date(year, month + 1, 1)


def _series(conn: sqlite3.Connection, periods) -> dict:
    labels, values = [], []
    for label, start, end in periods:
        value = consumption(conn, _midnight(start), _midnight(end))
        if value is not None:
            labels.append(label)
            values.append(value)
    return {"labels": labels, "values": values}


def _days(today: date, count: int):
    for i in reversed(range(count)):
        start = today - timedelta(days=i)
        yield start.strftime("%m-%d"), start, start + timedelta(days=1)


def _weeks(today: date, count: int):
    monday = today - timedelta(days=today.weekday())
    for i in reversed(range(count)):
        start = monday - timedelta(weeks=i)
        yield f"W{start.isocalendar().week:02d}", start, start + timedelta(weeks=1)


def _months(today: date, count: int):
    for i in reversed(range(count)):
        start = _month_start(today, i)
        yield start.strftime("%Y-%m"), start, _month_start(today, i - 1)


def dashboard(conn: sqlite3.Connection, now: datetime) -> dict:
    """Collect everything the dashboard template needs."""
    today = now.date()
    latest = conn.execute("SELECT * FROM measurements ORDER BY received_at DESC LIMIT 1").fetchone()
    history = conn.execute(
        "SELECT received_at, power_w FROM measurements WHERE received_at >= ? ORDER BY received_at",
        (_ts(now - timedelta(hours=24)),),
    ).fetchall()
    monday = today - timedelta(days=today.weekday())

    def total(start: date, end: date) -> float | None:
        return consumption(conn, _midnight(start), _midnight(end))

    return {
        "latest": latest,
        "stale": latest is None or datetime.strptime(latest["received_at"], db.TIME_FORMAT) < now - STALE_AFTER,
        "today": total(today, today + timedelta(days=1)),
        "week": total(monday, monday + timedelta(weeks=1)),
        "month": total(_month_start(today, 0), _month_start(today, -1)),
        "charts": {
            "history": {"labels": [row[0][11:16] for row in history], "values": [row[1] for row in history]},
            "days": _series(conn, _days(today, 7)),
            "weeks": _series(conn, _weeks(today, 4)),
            "months": _series(conn, _months(today, 6)),
        },
    }


EMPTY = {"latest": None, "stale": True, "today": None, "week": None, "month": None, "charts": {}}


def create_app(settings: config.Settings | None = None) -> Flask:
    settings = settings or config.load()
    app = Flask(__name__)

    @app.get("/")
    def index():
        try:
            with closing(db.connect(settings.db_path, readonly=True)) as conn:
                view = dashboard(conn, datetime.now())
        except sqlite3.OperationalError as e:
            log.warning("Database not readable yet: %s", e)
            view = EMPTY
        return render_template("index.html", settings=settings, **view)

    return app


app = create_app()
