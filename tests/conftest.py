import dataclasses
import os
from datetime import datetime

import pytest

from tasmeter import config, db


@pytest.fixture
def settings(tmp_path, monkeypatch):
    for name in list(os.environ):
        if name.startswith("TASMETER_"):
            monkeypatch.delenv(name)
    base = config.load()
    return dataclasses.replace(base, db_path=str(tmp_path / "test.db"))


@pytest.fixture
def conn(settings):
    db.init(settings.db_path)
    connection = db.connect(settings.db_path)
    yield connection
    connection.close()


def add(conn, when: str, kwh: float, watts: float = 100.0) -> None:
    db.insert(conn, datetime.fromisoformat(when), "", kwh, watts, "")
