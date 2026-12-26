"""Read one GitHub Actions jobs export per run attempt. No API requests."""

import argparse
import json
from datetime import datetime
from math import ceil
from pathlib import Path
from statistics import median

from check import SHARDS


def seconds(start, end):
    times = [datetime.fromisoformat(value.replace("Z", "+00:00")) for value in (start, end)]
    if any(t.tzinfo is None for t in times) or times[0] > times[1]:
        raise ValueError("invalid job timestamps")
    return (times[1] - times[0]).total_seconds()


def jobs(pages):
    rows = [row for page in pages for row in page["jobs"]]
    if not rows or any(page["total_count"] != len(rows) for page in pages):
        raise ValueError("incomplete export")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate job ID")
    if len({(r["run_id"], r["run_attempt"], r["head_sha"]) for r in rows}) != 1:
        raise ValueError("expected one run attempt per file")
    return rows


def batch(rows):
    names = {f"shard-{i}" for i in range(SHARDS)}
    by_name = {r["name"]: r for r in rows}
    if len(rows) != SHARDS + 1 or set(by_name) != names | {"verify"}:
        raise ValueError("expected all 20 shards and the verifier")
    for row in rows:
        if row["conclusion"] != "success":
            raise ValueError("only complete, successful shard trials qualify")
        seconds(row["created_at"], row["started_at"])
        seconds(row["started_at"], row["completed_at"])
    shards = [by_name[n] for n in names]
    end = by_name["verify"]["completed_at"]
    elapsed = max(seconds(r["created_at"], end) for r in shards)
    for row in shards:
        seconds(row["completed_at"], end)
    return dict(first_shard_created_to_verification_s=elapsed,
                slowest_shard_wait_s=max(seconds(r["created_at"], r["started_at"]) for r in shards))


def release_waits(groups, job, label, branch, deadline=None):
    if deadline is not None and (type(deadline) is not int or deadline < 0):
        raise ValueError("expected a nonnegative deadline in whole seconds")
    waits = []
    unstarted = 0
    seen = set()
    for rows in groups:
        selected = [r for r in rows if r["name"] == job]
        if len(selected) != 1:
            raise ValueError("expected one named release job")
        row = selected[0]
        if row["run_id"] in seen or row["run_attempt"] != 1:
            raise ValueError("supply distinct first attempts only")
        seen.add(row["run_id"])
        if row["head_branch"] != branch or row["labels"] != [label]:
            raise ValueError("mixed branch or label")
        if not row.get("started_at") or not row.get("runner_id"):
            unstarted += 1
            continue
        waits.append(seconds(row["created_at"], row["started_at"]))
    if not waits and deadline is None:
        raise ValueError("no recorded starts")
    waits.sort()
    result = dict(starts=len(waits), unstarted=unstarted, median_s=median(waits) if waits else None,
                  p95_nearest_rank_s=waits[ceil(.95 * len(waits)) - 1] if waits else None,
                  max_s=waits[-1] if waits else None)
    if deadline is not None:
        if not seen:
            raise ValueError("expected at least one export")
        on_time = sum(t <= deadline for t in waits)
        result.update(deadline_s=deadline, total=len(seen), on_time=on_time,
                      late_starts=len(waits) - on_time, confirmed_fraction=on_time / len(seen))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exports", nargs="+", type=Path)
    parser.add_argument("--release", nargs=3, metavar=("JOB", "LABEL", "BRANCH"))
    parser.add_argument("--deadline", type=int, help="release start deadline in seconds")
    args = parser.parse_args()
    if args.deadline is not None and not args.release:
        parser.error("--deadline requires --release")
    groups = [jobs(json.loads(file.read_text())) for file in args.exports]
    if args.release:
        print(json.dumps(release_waits(groups, *args.release, deadline=args.deadline)))
    elif len(groups) == 1:
        print(json.dumps(batch(groups[0])))
    else:
        parser.error("supply one shard export or use --release")
