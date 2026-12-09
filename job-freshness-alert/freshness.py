"""Queue one alert if the scheduled job misses an expected output deadline."""

from datetime import timedelta


SCHEMA = """
CREATE TABLE alert_outbox (
  job_id TEXT NOT NULL,
  expected_slot TEXT NOT NULL,
  kind TEXT NOT NULL,
  PRIMARY KEY (job_id, expected_slot, kind)
);
"""


def check(conn, *, job_id, now, expected_slot, grace, last_successful_slot, telemetry_ok):
    for instant in (now, expected_slot, last_successful_slot):
        if instant is not None and instant.utcoffset() != timedelta(0):
            raise ValueError("timestamps must be timezone-aware UTC")
    if grace < timedelta(0):
        raise ValueError("grace period cannot be negative")

    if not telemetry_ok:
        return "unknown"
    if last_successful_slot is not None and last_successful_slot >= expected_slot:
        return "fresh"
    if now < expected_slot + grace:
        return "pending"
    with conn:
        result = conn.execute(
            "INSERT INTO alert_outbox VALUES (?, ?, ?) "
            "ON CONFLICT (job_id, expected_slot, kind) DO NOTHING",
            (job_id, expected_slot.isoformat(), "missed-output"),
        )
    return "queued" if result.rowcount == 1 else "already-queued"
