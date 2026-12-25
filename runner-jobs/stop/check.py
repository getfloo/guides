"""Read a saved cap and two ordered Floo job snapshots. Never change a workflow."""

import argparse
import json
from decimal import Decimal
from pathlib import Path


def policy(cap):
    if cap.get("success") is not True:
        raise ValueError("expected a successful spend-cap response")
    data = cap["data"]
    cents = data["spend_cap_cents"]
    mode = data["spend_cap_policy"]
    exceeded = data["spend_cap_exceeded"]
    if type(exceeded) is not bool or (cents is not None and (type(cents) is not int or cents < 0)):
        raise ValueError("invalid cap")
    if not cents:
        return "no positive limit reported"
    if mode == "alerts_only":
        return "alerts only"
    if mode not in ("freeze_new_spend", "hard_stop"):
        return "unknown policy, check Billing"
    return f"{mode}, exceeded flag={exceeded}"


def index(snapshot):
    rows = {}
    jobs = snapshot["jobs"]
    if not isinstance(jobs, list) or len(jobs) > 50:
        raise ValueError("expected one recent jobs response")
    for row in jobs:
        key = row["job_id"]
        if type(key) is not int or key <= 0 or key in rows:
            raise ValueError("invalid or repeated job ID")
        rows[key] = row
    return rows


def action(row):
    state = row["status"]
    if state == "queued":
        return "queued, check org limit" if row.get("waiting_reason") else "queued, check GitHub"
    if state == "running":
        return "running, verify cancellation"
    if state == "ended" or not row.get("completed_at"):
        return "confirm outcome in GitHub"
    if state == "cancelled" and not row.get("started_at") and row.get("cost_usd") is None:
        return "cancelled, no recorded start"
    if state == "cancelled":
        return "cancelled, reconcile billed time"
    return "reconcile billed time"


def compare(cap, before, after):
    previous, current = index(before), index(after)
    lines = ["Org cap: " + policy(cap), "Check GitHub for outstanding runs before restoring capacity."]
    for key in sorted(previous.keys() | current.keys()):
        if key not in current:
            lines.append(f"{key} missing from latest snapshot, check GitHub")
            continue
        row = current[key]
        cost = row["cost_usd"]
        if cost is not None:
            amount = Decimal(str(cost))
            if not amount.is_finite() or amount < 0:
                raise ValueError("invalid cost")
        seen = "first seen" if key not in previous else "seen"
        value = "unreported" if cost is None else f"${amount:f}"
        lines.append(f"{key} {seen}: {action(row)}. Latest cost {value}")
    return lines


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, metavar="FILE",
                        help="cap.json before.json after.json, or no arguments for the sample")
    paths = parser.parse_args().files
    if not paths:
        sample = json.loads(Path(__file__).with_name("sample.json").read_text())
        inputs = [sample[k] for k in ("cap", "before", "after")]
    elif len(paths) == 3:
        inputs = [json.loads(p.read_text(), parse_float=Decimal) for p in paths]
    else:
        parser.error("provide cap.json before.json after.json together")
    print(*compare(*inputs), sep="\n")
