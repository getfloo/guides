"""Reconcile a planned overnight schedule with a synthetic list of final attempts."""

from collections import defaultdict
from csv import DictReader
from decimal import Decimal
from pathlib import Path
import sys

from trace import stamp


def report(rows, deadline=300):
    slots = defaultdict(list)
    ids = set()
    total = Decimal(0)
    missing = set()
    for row in rows:
        planned = stamp(row["scheduled"])
        attempts = slots[planned]
        job = row["job_id"]
        if row["result"] == "unobserved":
            if any(row[k] for k in ("job_id", "queued", "started", "completed", "cost_usd")):
                raise ValueError("unobserved slot contains a receipt")
            if planned in missing or attempts:
                raise ValueError("conflicting schedule rows")
            missing.add(planned)
            continue
        if planned in missing or not job or job in ids or row["result"] not in ("pass", "fail"):
            raise ValueError("expected one final row per job ID")
        ids.add(job)
        queued, start, end = (stamp(row[k]) for k in ("queued", "started", "completed"))
        if not planned <= queued <= start <= end:
            raise ValueError("timestamps out of order")
        if not row["cost_usd"]:
            raise ValueError("wait for a settled charge")
        charge = Decimal(row["cost_usd"])
        if not charge.is_finite() or charge < 0:
            raise ValueError("invalid charge")
        total += charge
        attempts.append((row["result"], (end - planned).total_seconds(),
                         (start - queued).total_seconds()))
    hits = 0
    for planned, attempts in sorted(slots.items()):
        first = min((elapsed for outcome, elapsed, _ in attempts if outcome == "pass"),
                    default=None)
        hits += first is not None and first <= deadline
        print(planned.isoformat(), "first_pass_s", first, "queue_s",
              [wait for _, _, wait in attempts])
    print(f"on time {hits}/{len(slots)}, unobserved {len(missing)}, "
          f"observed job charges ${total}")
    return hits, len(slots), len(missing), total


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("night.csv")
    with path.open(newline="") as f:
        report(DictReader(f))
