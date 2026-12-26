"""Distinguish a successful Gradle job from fresh execution of selected tasks."""
import argparse
from collections import Counter
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
import re

RATE = Decimal("0.007")
TASK = re.compile(r"(?::[a-zA-Z0-9_.-]+)+")
OUTCOMES = {"FROM-CACHE", "NO-SOURCE", "UP-TO-DATE", "SKIPPED", "FAILED"}


def inspect(lines, required):
    """Read plain console output for one Gradle invocation, without CI prefixes."""
    if not required or any(not TASK.fullmatch(t) for t in required):
        raise ValueError("Supply full task paths, for example :app:test")
    seen = {task: [] for task in required}
    for line in lines:
        parts = line.split()
        if len(parts) < 3 or parts[:2] != [">", "Task"] or parts[2] not in seen:
            continue
        if len(parts) == 3:
            status = "CHECK-REPORT"
        elif len(parts) == 4 and parts[3] in OUTCOMES:
            status = parts[3]
        else:
            status = "UNKNOWN"
        seen[parts[2]].append(status)
    return {t: (rows[0] if len(rows) == 1 else "AMBIGUOUS" if rows else "MISSING")
            for t, rows in seen.items()}


def replay(jobs):
    """Summarize only the four historical public jobs in linux.json."""
    if len(jobs) != 4 or len({j["id"] for j in jobs}) != 4:
        raise ValueError("Expected four distinct jobs")
    total = 0
    outcomes = Counter()
    tasks = set(jobs[0]["tasks"])
    if len(tasks) != 23 or any(not t.endswith(":test") for t in tasks):
        raise ValueError("Unexpected task scope")
    for job in jobs:
        if (job["conclusion"] != "success" or job["labels"] != ["ubuntu-latest"]
                or job["name"] != "Build / Linux" or set(job["tasks"]) != tasks):
            raise ValueError("Job or task selection changed")
        lines = [f"> Task {t} {s}" for t, s in job["tasks"].items()]
        result = inspect(lines, tasks)
        if set(result.values()) - {"NO-SOURCE", "FROM-CACHE"}:
            raise ValueError("Recheck the execution evidence for this sample")
        outcomes.update(result.values())
        start, end = (datetime.strptime(job[k], "%Y-%m-%dT%H:%M:%SZ")
                      for k in ("started_at", "completed_at"))
        if end <= start:
            raise ValueError("Invalid job window")
        total += int((end - start).total_seconds())
    return total, outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--task", action="append", help="full task path, repeat as needed")
    args = parser.parse_args()
    if args.log is None and not args.task:
        jobs = json.loads(Path(__file__).with_name("linux.json").read_text())
        seconds, counts = replay(jobs)
        credits = seconds * RATE / 60
        print(f"{len(jobs)} green jobs, {seconds} job-seconds, "
              f"{counts['FROM-CACHE']} FROM-CACHE, {counts['NO-SOURCE']} NO-SOURCE")
        print(f"Model: {credits:.6f} credits total, {credits/len(jobs):.6f} per green job")
        print("Cost per fresh test pass unavailable for these tasks")
        return 0
    if not args.log or not args.task:
        parser.error("Use --log and --task together")
    try:
        with args.log.open(encoding="utf-8") as lines:
            result = inspect(lines, args.task)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    for task, status in result.items():
        print(task, status)
    if set(result.values()) != {"CHECK-REPORT"}:
        return 1
    print("Check the Gradle exit code and fresh reports for the expected tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
