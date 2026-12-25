"""Summarize one Floo runner-jobs response without making a request."""

import json
import sys
from datetime import datetime
from decimal import Decimal


def elapsed(start, end):
    if start is None or end is None:
        return None
    a, b = (datetime.fromisoformat(t.replace("Z", "+00:00")) for t in (start, end))
    if a.tzinfo is None or b.tzinfo is None or b < a:
        raise ValueError("invalid or unordered job timestamps")
    return (b - a).total_seconds()


def report(snapshot):
    rows = []
    seen = set()
    costs = {}
    for job in snapshot["jobs"]:
        jid = job["job_id"]
        if jid in seen:
            raise ValueError("duplicate job ID in snapshot")
        seen.add(jid)
        repo = job["repo"]
        amount = job["cost_usd"]
        if amount is not None:
            amount = Decimal(str(amount))
            if not amount.is_finite() or amount < 0:
                raise ValueError("invalid job cost")
        started, ended = job["started_at"], job["completed_at"]
        state = job["status"]
        if amount is None:
            bucket = "unpriced"
        elif not started or not ended or state in ("running", "queued"):
            bucket = "provisional"
        else:
            bucket = "completed"
        group = costs.setdefault(repo, {"completed_usd": Decimal(0), "completed": 0,
                                        "provisional": 0, "unpriced": 0})
        group[bucket] += 1
        if bucket == "completed":
            group["completed_usd"] += amount
        rows.append(dict(repo=repo, job_id=jid, label=job["label"], status=state,
                         queue_s=elapsed(job["queued_at"], started),
                         run_s=elapsed(started, ended), cost_usd=amount, bucket=bucket))
    return {"recent_jobs": rows, "recent_by_repo": costs,
            "org_period": snapshot["period"], "at_50_row_limit": len(rows) == 50}


if __name__ == "__main__":
    print(json.dumps(report(json.load(sys.stdin, parse_float=Decimal)), indent=2, default=str))
