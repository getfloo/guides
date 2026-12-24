"""Cost to get all required checks green at least once for a commit."""
import argparse
import csv
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

FIELDS = "trial sha run attempt job result charge unit".split()


def summarize(stream, required):
    jobs = set(required)
    if not jobs or len(jobs) != len(required) or "" in jobs:
        raise ValueError("List each required job once")
    rows = csv.DictReader(stream)
    if sorted(rows.fieldnames or []) != sorted(FIELDS):
        raise ValueError("Expected the commits.csv header")
    unit = None
    runs = defaultdict(dict)
    totals = defaultdict(Decimal)
    cohort = defaultdict(set)
    for row in rows:
        if None in row or any(not (row[k] or "").strip() for k in FIELDS):
            raise ValueError(f"Incomplete record on line {rows.line_num}")
        trial, sha, run, attempt, job, result, charge, currency = (
            row[k].strip() for k in FIELDS
        )
        try:
            number = int(attempt)
            amount = Decimal(charge)
        except (ValueError, InvalidOperation):
            raise ValueError(f"Bad number on line {rows.line_num}") from None
        if number < 1 or not amount.is_finite() or amount < 0:
            raise ValueError("Use positive attempts and finite nonnegative charges")
        if job not in jobs or result not in {"success", "failure", "cancelled"}:
            raise ValueError(f"Unknown job or result on line {rows.line_num}")
        unit = unit or currency
        if currency != unit:
            raise ValueError("Convert charges to one unit first")
        key = (trial, sha, run)
        attempt_jobs = runs[key].setdefault(number, {})
        if job in attempt_jobs:
            raise ValueError(f"Duplicate job attempt on line {rows.line_num}")
        attempt_jobs[job] = result
        totals[trial] += amount
        cohort[trial].add(sha)

    if not runs:
        raise ValueError("No attempts")
    if len({frozenset(shas) for shas in cohort.values()}) != 1:
        raise ValueError("Each trial must include the same commits")
    passed = defaultdict(set)
    for (trial, sha, run), attempts in runs.items():
        if sorted(attempts) != list(range(1, len(attempts) + 1)) or set(attempts[1]) != jobs:
            raise ValueError(f"Missing attempts or initial jobs for {trial}/{sha}/{run}")
        state = {}
        for number in sorted(attempts):
            # Only a partial rerun of this same workflow can retain previous jobs.
            state.update(attempts[number])
            if all(result == "success" for result in state.values()):
                passed[trial].add(sha)

    for trial in sorted(totals):
        count = len(passed[trial])
        total = totals[trial]
        ratio = total / count if count else None
        yield trial, len(cohort[trial]), count, unit, total, ratio


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--required", nargs="+", required=True)
    args = parser.parse_args()
    try:
        with args.csv.open(newline="", encoding="utf-8-sig") as stream:
            for trial, n, passed, unit, total, ratio in summarize(stream, args.required):
                value = f"{ratio:.4f}" if ratio is not None else "undefined"
                print(f"{trial}: {passed}/{n} passed, {total} {unit}, {value} per passing commit")
    except (OSError, ValueError) as error:
        parser.error(str(error))
