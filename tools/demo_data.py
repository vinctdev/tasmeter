"""Fill a database with realistic demo readings, e.g. for screenshots or trying the dashboard.

Usage: python tools/demo_data.py demo.db [days]
"""

import math
import random
import sys
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tasmeter import db  # noqa: E402

INTERVAL = timedelta(minutes=5)


def household_power(moment: datetime) -> float:
    """Typical household load in watts: base load, morning and evening peaks, random spikes."""
    hour = moment.hour + moment.minute / 60
    load = 120.0
    load += 600 * math.exp(-((hour - 7.5) ** 2) / 1.5)
    load += 450 * math.exp(-((hour - 12.5) ** 2) / 2.0)
    load += 900 * math.exp(-((hour - 19.0) ** 2) / 4.0)
    if moment.weekday() >= 5:
        load *= 1.2
    if random.random() < 0.05:
        load += random.choice([800, 1500, 2200])
    return round(load * random.uniform(0.85, 1.15))


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = sys.argv[1]
    days = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    if Path(path).exists():
        sys.exit(f"{path} already exists, refusing to overwrite.")

    db.init(path)
    now = datetime.now().replace(second=0, microsecond=0)
    moment = now - timedelta(days=days)
    energy = 12345.0
    with closing(db.connect(path)) as conn, conn:
        while moment <= now:
            power = household_power(moment)
            energy += power * INTERVAL.total_seconds() / 3_600_000
            conn.execute(
                "INSERT INTO measurements (received_at, device_time, energy_total_kwh, power_w, meter_id)"
                " VALUES (?, ?, ?, ?, ?)",
                (moment.strftime(db.TIME_FORMAT), moment.isoformat(), round(energy, 3), power, "DEMO000001"),
            )
            moment += INTERVAL
    print(f"Wrote {days} days of demo data to {path}")


if __name__ == "__main__":
    main()
