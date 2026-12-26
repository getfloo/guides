"""Replay one public Linux matrix locally. No network or workflow dispatch."""
import argparse
from datetime import datetime
from decimal import Decimal
from itertools import permutations, product
import json
from pathlib import Path

SOURCE = Path(__file__).with_name("linux.json")
REVISION = "66476eb40977eb2c8648fc005c9f0026e4253a46"
JOBS = {20: 158602175024, 22: 158602175181, 24: 158602175089, 26: 158602175163}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def stamp(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def seconds(end, start):
    return int((end - start).total_seconds())


def measure(rows):
    require(len(rows) == len(JOBS), "need the four Linux jobs")
    durations, starts, finishes, caches = {}, [], [], set()
    install = tests = restored = 0
    for job in rows:
        version = next((v for v, n in JOBS.items() if job["id"] == n), None)
        require(version is not None and version not in durations, "wrong or duplicate job")
        require(job["head_sha"] == REVISION and job["run_id"] == 51337699753
                and job["run_attempt"] == 1, "different revision or attempt")
        require(job["name"] == f"test-unit ({version}, ubuntu-latest)"
                and job["labels"] == ["ubuntu-latest"], "different target")
        require(job["conclusion"] == "success", "incomplete passing matrix")
        cache = job["cache"]
        require(cache["primary_hit"] is True and cache["key"]
                and type(cache["bytes"]) is int and cache["bytes"] > 0, "unknown restore")
        caches.add((cache["key"], cache["bytes"]))
        restored += cache["bytes"]
        created, start, end = [stamp(job[k]) for k in ("created_at", "started_at", "completed_at")]
        require(created <= start < end, "invalid job window")
        starts.append(created)
        finishes.append(end)
        durations[version] = seconds(end, start)
        steps = job["steps"]
        require([s["name"] for s in steps] == ["Install", "Run tests"], "missing work")
        previous = start
        for step in steps:
            a, b = stamp(step["started_at"]), stamp(step["completed_at"])
            require(step["conclusion"] == "success" and previous <= a < b <= end,
                    "skipped, failed or overlapping work")
            if step["name"] == "Install":
                install += seconds(b, a)
            else:
                tests += seconds(b, a)
            previous = b
    require(len(caches) == 1 and len(set(starts)) == 1, "need one cache and creation time")
    return durations, seconds(max(finishes), min(starts)), install, tests, restored


def best_split(durations, slots):
    """Exact minimum for four independent jobs on identical, immediately free workers."""
    require(1 <= slots <= len(durations) == 4, "choose one to four workers")
    versions = sorted(durations)
    def schedule(assignment):
        groups = [[] for _ in range(slots)]
        for v, lane in zip(versions, assignment):
            groups[lane].append(v)
        return max(sum(durations[v] for v in g) for g in groups), groups
    return min(schedule(a) for a in product(range(slots), repeat=4))


def two_slot_finish(durations, order):
    """First free worker takes the next ready job. No assumptions about GitHub order."""
    require(sorted(order) == sorted(durations), "each version must run once")
    busy = [0, 0]
    for version in order:
        busy.sort()
        busy[0] += durations[version]
    return max(busy)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deadline", type=int, default=120, help="seconds from Linux job creation")
    args = parser.parse_args()
    if args.deadline <= 0:
        parser.error("deadline must be positive")
    work, elapsed, install, tests, restored = measure(json.loads(SOURCE.read_text()))
    total = sum(work.values())
    print(f"Observed: 4/4 Linux jobs passed in {elapsed}s from creation, {total} job-seconds")
    print(f"Four primary hits: {restored:,} archive bytes in total")
    print(f"Serial steps at observed speed: {tests}s tests + {install}s installs")
    print(f"Serial test-only slack: {args.deadline-tests:+d}s")
    print("Model: unchanged job durations, ideal placement, no waiting or startup penalty")
    for slots in range(1, 5):
        duration, groups = best_split(work, slots)
        print(f"{slots} slots: {duration}s, slack {args.deadline-duration:+d}s, Node {groups}")
    latest, order = max((two_slot_finish(work, order), order) for order in permutations(work))
    print(f"Slowest first-free two-slot order: {latest}s, Node {order}")
    cost = Decimal("0.007") * total / 60
    print(f"Modeled Floo usage: {cost:.6f} credits per matrix, {cost/4:.6f} per passing job")


if __name__ == "__main__":
    main()
