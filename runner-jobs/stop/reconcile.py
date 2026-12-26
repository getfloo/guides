"""Join a local incident list to a saved runner snapshot. Never change capacity."""

import argparse
from decimal import Decimal
import json
from pathlib import Path

from check import index


def reconcile(requests, latest):
    jobs = index(latest)
    terminal = {"success", "failure", "cancelled", "skipped", "timed_out", "neutral"}
    seen, linked = set(), set()
    follow_up, unknown = [], []
    reported = Decimal(0)
    if not requests:
        raise ValueError("empty incident")
    for request in requests:
        key, state, job = request["id"], request["stage"], request["job_id"]
        if not isinstance(key, str) or not key.strip() or key != key.strip() or key in seen:
            raise ValueError("missing or duplicate incident ID")
        seen.add(key)
        if state not in {"pending", "active", "closed"}:
            raise ValueError("unknown incident stage")
        if state != "closed":
            follow_up.append(key)
        if job is None:
            if state == "closed":
                follow_up.append(key)
            unknown.append(key)
            continue
        if type(job) is not int or job <= 0 or job in linked:
            raise ValueError("invalid or duplicate job link")
        linked.add(job)
        row = jobs.get(job)
        if not row or row.get("cost_usd") is None:
            unknown.append(key)
        else:
            cost = Decimal(str(row["cost_usd"]))
            if not cost.is_finite() or cost < 0:
                raise ValueError("invalid reported cost")
            reported += cost
        if state == "closed" and (not row or not row.get("completed_at")
                                  or row.get("status") not in terminal):
            follow_up.append(key)
    return dict(check_runs=follow_up, missing_charge=unknown, reported_usd=str(reported))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    if not args.files:
        requests = [dict(id="A", stage="closed", job_id=2),
                    dict(id="B", stage="pending", job_id=None),
                    dict(id="C", stage="active", job_id=1),
                    dict(id="D", stage="closed", job_id=4)]
        latest = json.loads(Path(__file__).with_name("sample.json").read_text())["after"]
    elif len(args.files) == 2:
        requests, latest = [json.loads(p.read_text(), parse_float=Decimal) for p in args.files]
    else:
        parser.error("provide the incident list and latest snapshot together")
    print(json.dumps(reconcile(requests, latest), indent=2))
