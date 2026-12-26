"""Reprice selected public service jobs for an existing private plan after allowances."""
import argparse
from collections import Counter
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path

FILE = Path(__file__).with_name("jobs.json")
RATE = {"Floo": Decimal("0.007"), "Depot": Decimal("0.012")}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def timestamp(field):
    return datetime.strptime(field, "%Y-%m-%dT%H:%M:%SZ")


def totals(jobs):
    seen = set()
    outcomes = Counter()
    elapsed = setup = 0
    for job in jobs:
        require(job["id"] not in seen, "duplicate job")
        seen.add(job["id"])
        require(job["name"] == "PHP 8.4 - PHPUnit 13.0.3 - prefer-stable"
                and job["labels"] == ["ubuntu-26.04"], "different test or image")
        result = job["conclusion"]
        require(result in ("success", "cancelled", "failure"), "unfinished or skipped job")
        start, end = timestamp(job["started_at"]), timestamp(job["completed_at"])
        require(start < end, "missing assigned time")
        steps = job["steps"]
        require([s["name"] for s in steps] == ["Initialize containers", "Execute tests"],
                "expected both recorded steps")
        require(steps[0]["conclusion"] == "success" and steps[1]["conclusion"] == result,
                "check container startup and test outcome separately")
        init, ready, test, done = [timestamp(s[k]) for s in steps
                                   for k in ("started_at", "completed_at")]
        require(start <= init < ready <= test < done <= end, "invalid step window")
        elapsed += int((end - start).total_seconds())
        setup += int((ready - init).total_seconds())
        outcomes[result] += 1
    require(outcomes["success"] > 0, "no passing job")
    return elapsed, setup, outcomes


def price(rows, extra_seconds=0):
    require(type(extra_seconds) is int and extra_seconds >= 0, "expected nonnegative seconds")
    elapsed, setup, counts = totals(rows)
    additional = extra_seconds * sum(counts.values())
    unit = Decimal(60 * counts["success"])
    return ((elapsed + additional) * RATE["Floo"] / unit, elapsed * RATE["Depot"] / unit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extra-seconds", type=int, default=0,
                        help="additional Floo billed seconds on every assigned job")
    args = parser.parse_args()
    jobs = json.loads(FILE.read_text())
    elapsed, setup, counts = totals(jobs)
    floo, depot = price(jobs, args.extra_seconds)
    print(f"GitHub sample: {elapsed}s including {setup}s initializing containers")
    print(f"Passed {counts['success']}, failed {counts['failure']}, cancelled {counts['cancelled']}")
    print(f"Model per pass: {floo:.6f} Floo credits, USD {depot:.6f} on Depot")


if __name__ == "__main__":
    main()
