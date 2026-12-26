"""Synthetic month boundary for completed jobs. No account or billing input."""

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal


def utc(text):
    stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("timestamps need an offset")
    return stamp.astimezone(timezone.utc)


@dataclass(frozen=True)
class Job:
    job_id: int
    queued: str
    started: str | None
    ended: str
    # Synthetic usage interval starts and charges. These are NOT fields in the jobs export.
    charges: tuple[tuple[str, str], ...]


JOBS = (
    Job(101, "2026-11-30T23:57Z", "2026-11-30T23:59Z", "2026-12-01T00:01Z",
        (("2026-11-30T23:59Z", "0.0035"), ("2026-12-01T00:00Z", "0.0035"))),
    Job(102, "2026-11-30T23:59Z", "2026-12-01T00:01Z", "2026-12-01T00:03Z",
        (("2026-12-01T00:01Z", "0.0070"),)),
    Job(103, "2026-12-01T00:02Z", None, "2026-12-01T00:03Z", ()),
)


def month(jobs, start, end):
    """Replay one complete synthetic set. Only the interval start selects a charge."""
    lower, upper = utc(start), utc(end)
    if lower >= upper:
        raise ValueError("empty period")
    count, seconds, seen = 0, 0, set()
    usd = Decimal(0)
    for job in jobs:
        if job.job_id in seen:
            raise ValueError("duplicate job ID")
        seen.add(job.job_id)
        queued, ended = utc(job.queued), utc(job.ended)
        if ended < queued:
            raise ValueError("completion before queue")
        count += lower <= queued < upper
        if job.started is not None:
            started = utc(job.started)
            if not queued <= started <= ended:
                raise ValueError("bad start time")
            if lower <= started < upper:
                seconds += (ended - started).total_seconds()
        for when, raw in job.charges:
            amount = Decimal(raw)
            if not amount.is_finite() or amount < 0:
                raise ValueError("invalid charge")
            if lower <= utc(when) < upper:
                usd += amount
    return count, seconds / 60, usd


if __name__ == "__main__":
    print("job ID / whole-job USD")
    for job in JOBS:
        print(job.job_id, sum(Decimal(x) for _, x in job.charges) if job.charges else "unpriced")
    print("UTC month / jobs queued / minutes by start / metered USD")
    for name, start, end in (("Nov", "2026-11-01", "2026-12-01"), ("Dec", "2026-12-01", "2027-01-01")):
        print(name, *month(JOBS, start + "T00:00Z", end + "T00:00Z"))
