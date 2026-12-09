import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from freshness import SCHEMA, check

slot = datetime(2026, 12, 10, 2, tzinfo=timezone.utc)
previous = slot - timedelta(days=1)
grace = timedelta(minutes=15)


def verdict(conn, now, success, *, telemetry_ok=True, job_id="stock"):
    return check(
        conn,
        job_id=job_id,
        now=now,
        expected_slot=slot,
        grace=grace,
        last_successful_slot=success,
        telemetry_ok=telemetry_ok,
    )


with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "alerts.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(SCHEMA)
        assert verdict(conn, slot + timedelta(minutes=14, seconds=59), previous) == "pending"
        assert verdict(conn, slot + grace, previous, telemetry_ok=False) == "unknown"
        assert verdict(conn, slot + grace, previous) == "queued"
        assert verdict(conn, slot + grace, slot) == "fresh"
        assert verdict(conn, slot + grace, slot, job_id="another-healthy-job") == "fresh"
    with closing(sqlite3.connect(path)) as replacement:
        assert verdict(replacement, slot + grace + timedelta(minutes=1), previous) == "already-queued"
        assert replacement.execute("SELECT * FROM alert_outbox").fetchall() == [
            ("stock", slot.isoformat(), "missed-output")
        ]
    print("PASS: no early notice or false notice for missing telemetry")
    print("PASS: exactly one alert row at deadline, even after the watcher restarts")
