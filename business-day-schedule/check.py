from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HOUSE_ZONE = ZoneInfo("America/New_York")


def business_date(instant):
    local = instant.astimezone(HOUSE_ZONE)
    if local.weekday() < 5 and local.hour == 9 and local.minute == 0:
        return local.date()
    return None


def utc_polls(start, stop):
    while start < stop:
        yield start
        start += timedelta(hours=1)


def check_period(start, stop, expected):
    claimed = set()
    calls = []
    for instant in utc_polls(start, stop):
        # Deliver each wake twice. An in-memory uniqueness check illustrates the ledger contract.
        for _ in range(2):
            day = business_date(instant)
            if day is not None and day not in claimed:
                claimed.add(day)
                calls.append((day.isoformat(), instant.hour))
    assert calls == expected, calls


check_period(
    datetime(2026, 3, 6, tzinfo=timezone.utc),
    datetime(2026, 3, 10, tzinfo=timezone.utc),
    [("2026-03-06", 14), ("2026-03-09", 13)],
)
print("PASS: spring UTC hour changes from 14 to 13, with one run per business date")

check_period(
    datetime(2026, 10, 30, tzinfo=timezone.utc),
    datetime(2026, 11, 3, tzinfo=timezone.utc),
    [("2026-10-30", 13), ("2026-11-02", 14)],
)
print("PASS: fall UTC hour changes from 13 to 14, with one run per business date")
