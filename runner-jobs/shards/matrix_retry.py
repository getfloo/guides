"""Replay one public pytest retry offline. Scope and pricing assumptions in README."""
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path

RUN = 51803666680
SHA = "1fb1f5d97befb9d0250d72c104731d798fec8a8e"
TEST = "build (ubuntu-py310-xdist)"
RATE = Decimal("0.007")


def snapshot():
    return json.loads(Path(__file__).with_name("pytest_retry.json").read_text())


def utc(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def index(attempt, number):
    if (attempt["id"], attempt["head_sha"], attempt["run_attempt"]) != (RUN, SHA, number):
        raise ValueError("Wrong run, revision or attempt")
    rows = attempt["jobs"]
    names = {row["name"]: row for row in rows}
    if (attempt["total_count"] != 33 or len(rows) != 33 or len(names) != 33
            or len({row["id"] for row in rows}) != 33):
        raise ValueError("Expected all 33 distinct jobs")
    return names


def compare(attempts):
    first, retry = attempts
    original, latest = index(first, 1), index(retry, 2)
    if original.keys() != latest.keys() or not {TEST, "check"} <= original.keys():
        raise ValueError("Matrix changed")
    start, boundary = utc(first["run_started_at"]), utc(retry["run_started_at"])
    fresh = set()
    initial = repeated = carried = 0
    for name, old in original.items():
        new = latest[name]
        if old["labels"] != new["labels"] or old["labels"] not in (
                ["ubuntu-latest"], ["windows-latest"], ["macos-latest"]):
            raise ValueError("Unexpected runner label")
        expected = "failure" if name in (TEST, "check") else "success"
        if old["conclusion"] != expected or new["conclusion"] != "success":
            raise ValueError("Unexpected job result")
        a, b = utc(old["started_at"]), utc(old["completed_at"])
        c, d = utc(new["started_at"]), utc(new["completed_at"])
        if not (start <= a < b <= boundary and c < d):
            raise ValueError("Invalid timing")
        linux = old["labels"] == ["ubuntu-latest"]
        if linux:
            initial += int((b - a).total_seconds())
        if c >= boundary:
            fresh.add(name)
            if linux:
                repeated += int((d - c).total_seconds())
        elif (a, b, old["conclusion"]) != (c, d, new["conclusion"]):
            raise ValueError("Unmatched earlier execution")
        elif linux:
            carried += int((b - a).total_seconds())
    if fresh != {TEST, "check"} or any(original[j]["labels"] != ["ubuntu-latest"] for j in fresh):
        raise ValueError("Expected only the Linux test and dependent check to run again")
    return initial, repeated, carried


def main():
    initial, repeated, carried = compare(snapshot())
    print(f"Observed Linux job-seconds: first {initial}, retry {repeated}")
    print(f"Modeled extra Linux job-seconds for a full retry: {carried}")
    for choice, seconds in (("Partial", repeated), ("Full replay", repeated + carried)):
        print(f"{choice}: {seconds} retry seconds, {seconds * RATE / 60:.6f} retry credits, "
              f"{(initial + seconds) * RATE / 60:.6f} credits through one pass (modeled)")


if __name__ == "__main__":
    main()
