"""Replay observed four-core Depot jobs against a shared paid Pro CPU limit."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

LABEL = "depot-ubuntu-24.04-4"
LIMIT = 16


def sample():
    return json.loads(Path(__file__).with_name("overlap.json").read_text())


def select(pages):
    """Read one attempt from gh api --paginate --slurp output."""
    if not isinstance(pages, list) or not pages:
        raise ValueError("expected a nonempty list of job pages for one attempt")
    jobs = [j for page in pages for j in page["jobs"]]
    if any(page["total_count"] != len(jobs) for page in pages):
        raise ValueError("missing or extra page")
    if len({j["id"] for j in jobs}) != len(jobs):
        raise ValueError("duplicate job in pages")
    if len({(j["run_id"], j["run_attempt"], j["head_sha"]) for j in jobs}) != 1:
        raise ValueError("supply a single run, attempt and revision per file")
    return [j for j in jobs if j["labels"] == [LABEL] and j["conclusion"] != "skipped"]


def stamp(value):
    if not value:
        raise ValueError("need finished jobs with both timestamps")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def replay(jobs, other=0, keep=()):
    if not 0 <= other <= LIMIT:
        raise ValueError("other vCPUs must be between 0 and 16")
    ids = {j["id"] for j in jobs}
    if len(ids) != len(jobs):
        raise ValueError("duplicate job")
    if not set(keep) <= ids:
        raise ValueError("unknown job to keep on Depot")
    events = Counter()
    for job in jobs:
        if (job["labels"] != [LABEL] or
                job["conclusion"] not in ("success", "failure", "cancelled", "timed_out")):
            raise ValueError("check job label and result")
        start, end = stamp(job["started_at"]), stamp(job["completed_at"])
        if end <= start:
            raise ValueError("check job window")
        if job["id"] not in keep:
            events[start] += 4
            events[end] -= 4
    if not events:
        raise ValueError("no matching job windows to move")
    peak = active = over = 0
    times = sorted(events)
    for start, end in zip(times, times[1:]):
        active += events[start]
        peak = max(peak, active)
        if active + other > LIMIT:
            over += int((end - start).total_seconds())
    return peak, over


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", type=Path, nargs="+", help="one local JSON file per attempt")
    parser.add_argument("--other-vcpus", type=int, default=0, help="held throughout the replay")
    parser.add_argument("--list", action="store_true", help="print selected run and job IDs locally")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--keep", type=int, action="append", default=[], help="job ID to leave on Depot")
    group.add_argument("--pilot", type=int, help="only move this one selected job ID")
    args = parser.parse_args()
    try:
        jobs = sample()
        if args.pages:
            jobs = [j for p in args.pages for j in select(json.loads(p.read_text()))]
        keep = set(args.keep)
        if args.pilot is not None:
            ids = {j["id"] for j in jobs}
            if args.pilot not in ids:
                raise ValueError("unknown pilot job")
            keep = ids - {args.pilot}
        peak, over = replay(jobs, args.other_vcpus, keep)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    if args.list:
        for j in jobs:
            action = "keep" if j["id"] in keep else "move"
            print(action, j["run_id"], j["id"], j["started_at"], j["completed_at"])
    print(f"Selected {len(jobs)} jobs on {LABEL}. Move {len(jobs) - len(keep)}.")
    print(f"Peak {peak} vCPUs plus {args.other_vcpus} other, paid Pro limit {LIMIT}.")
    print(f"Over limit for {over} s at original times. Queue delay unknown.")


if __name__ == "__main__":
    main()
