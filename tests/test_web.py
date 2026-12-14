from datetime import datetime

from conftest import add

from tasmeter import db, web


def test_consumption_uses_last_reading_before_boundaries(conn):
    add(conn, "2026-03-01 23:00:00", 100.0)
    add(conn, "2026-03-02 12:00:00", 104.0)
    add(conn, "2026-03-02 23:50:00", 105.5)
    add(conn, "2026-03-03 00:10:00", 105.6)
    assert web.consumption(conn, datetime(2026, 3, 2), datetime(2026, 3, 3)) == 5.5


def test_consumption_when_recording_starts_mid_period(conn):
    add(conn, "2026-03-02 12:00:00", 50.0)
    add(conn, "2026-03-02 18:00:00", 52.0)
    assert web.consumption(conn, datetime(2026, 3, 2), datetime(2026, 3, 3)) == 2.0


def test_consumption_without_data(conn):
    assert web.consumption(conn, datetime(2026, 3, 2), datetime(2026, 3, 3)) is None


def test_consumption_ignores_counter_reset(conn):
    add(conn, "2026-03-01 23:00:00", 100.0)
    add(conn, "2026-03-02 12:00:00", 3.0)
    assert web.consumption(conn, datetime(2026, 3, 2), datetime(2026, 3, 3)) is None


def test_week_across_year_boundary(conn):
    # ISO week 1 of 2026 runs from Mon 2025-12-29 to Sun 2026-01-04.
    add(conn, "2025-12-28 23:00:00", 10.0)
    add(conn, "2025-12-31 12:00:00", 15.0)
    add(conn, "2026-01-02 12:00:00", 20.0)
    add(conn, "2026-01-04 23:00:00", 24.0)
    view = web.dashboard(conn, datetime(2026, 1, 4, 23, 30))
    assert view["week"] == 14.0
    assert view["charts"]["weeks"] == {"labels": ["W52", "W01"], "values": [0.0, 14.0]}


def test_months_across_year_boundary(conn):
    add(conn, "2025-11-15 12:00:00", 100.0)
    add(conn, "2025-12-31 23:00:00", 150.0)
    add(conn, "2026-01-20 12:00:00", 180.0)
    view = web.dashboard(conn, datetime(2026, 1, 20, 13, 0))
    assert view["charts"]["months"] == {"labels": ["2025-11", "2025-12", "2026-01"], "values": [0.0, 50.0, 30.0]}
    assert view["month"] == 30.0


def test_stale_flag(conn):
    add(conn, "2026-03-02 12:00:00", 1.0)
    assert web.dashboard(conn, datetime(2026, 3, 2, 12, 5))["stale"] is False
    assert web.dashboard(conn, datetime(2026, 3, 2, 13, 0))["stale"] is True


def test_index_renders_without_database(settings):
    client = web.create_app(settings).test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert b"n/a" in response.data


def test_index_renders_with_data(settings, conn):
    db.insert(conn, datetime.now(), "", 1234.5, 456, "DEMO000001")
    response = web.create_app(settings).test_client().get("/")
    assert response.status_code == 200
    assert b"456" in response.data
    assert b"1234.50" in response.data
    assert b"DEMO000001" not in response.data  # meter ID is not shown
