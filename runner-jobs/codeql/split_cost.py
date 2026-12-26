"""Replay a fixed public sample and price the same windows on a private repo."""
import argparse
import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path

SCAN = "dynamic/github-code-scanning/codeql"
CI = ".github/workflows/ci.yml"
S = ".github/workflows/langchain-floo-sandbox.yml"
H = ".github/workflows/langchain-floo.yml"
# PR head, package workflow, CodeQL run, CI run, package run
HEADS = [
    ("258a0e887a1a4da4809648ccf2d55197881cb355", S, "51687379600", "51687381475", "51687381454"),
    ("60182b39b95af64af852de8fdadda438402d768e", S, "51687787348", "51687793508", "51687793482"),
    ("1267512f4b5972ea63bb47f1e990c3961c616bd3", H, "51733211184", "51733214196", "51733214292"),
    ("55da41ae3bf3113ee88c9d0319fb4414d83efeac", H, "51733507008", "51733510783", "51733510872"),
]
SMALL = "floo-2vcpu-4gib-ubuntu-2404"
LARGE = "floo-4vcpu-8gib-ubuntu-2404"
RATES = {SMALL: Decimal("0.0025"), LARGE: Decimal("0.005")}
ANALYSES = {f"Analyze ({lang})": "ubuntu-latest"
            for lang in ("rust", "python", "actions", "javascript-typescript")}


def records():
    with Path(__file__).with_name("jobs.csv").open() as stream:
        return list(csv.DictReader(stream))


def replay(rows):
    expected = {}
    for head, package, scans, ci, build in HEADS:
        for run, path, jobs in [
            (scans, SCAN, ANALYSES),
            (ci, CI, {"test": LARGE, "pr-check": SMALL, "coverage": LARGE}),
            (build, package, {"build": SMALL, "publish": SMALL}),
        ]:
            for name, label in jobs.items():
                expected[run, name] = (head, path, label)
    seen = set()
    failed = set()
    seconds = minutes = 0
    credit_seconds = Decimal(0)
    outcomes = {}
    for row in rows:
        run, name, head = row["run"], row["name"], row["head"]
        scan = row["path"] == SCAN
        if (expected.pop((run, name), None) != (head, row["path"], row["label"]) or
                row["event"] != ("dynamic" if scan else "pull_request") or
                row["attempt"] != "1" or not row["job"].isdecimal() or row["job"] in seen):
            raise ValueError("unexpected revision, run, job, label or attempt")
        seen.add(row["job"])
        result = row["result"]
        state = outcomes.setdefault(run, [row["workflow_result"], "success"])
        if state[0] != row["workflow_result"]:
            raise ValueError("inconsistent workflow results")
        if name in ("coverage", "publish"):
            if result != "skipped":
                raise ValueError("expected skip")
            continue
        if result not in ("success", "failure"):
            raise ValueError("expected a completed job")
        if result == "failure":
            failed.add(head)
            state[1] = "failure"
        start, end = (datetime.strptime(row[k], "%Y-%m-%dT%H:%M:%SZ")
                      for k in ("started", "finished"))
        duration = int((end - start).total_seconds())
        if duration <= 0:
            raise ValueError("invalid window")
        if scan:
            seconds += duration
            minutes += (duration + 59) // 60
        else:
            credit_seconds += duration * RATES[row["label"]]
    if expected or any(actual != computed for actual, computed in outcomes.values()):
        raise ValueError("incomplete sample or inconsistent outcome")
    return seconds, minutes, credit_seconds / 60, len(HEADS) - len(failed)


def overage(minutes, remaining):
    if remaining < 0:
        raise ValueError("remaining minutes must be nonnegative")
    return max(0, minutes - remaining) * Decimal("0.006")


def per_pass(amount, passes):
    return f"{amount / passes:.6f}" if passes else "undefined"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remaining", type=int, default=0, help="unused private Linux minutes")
    args = parser.parse_args()
    if args.remaining < 0:
        parser.error("--remaining cannot be negative")
    seconds, minutes, credits, passes = replay(records())
    usd = overage(minutes, args.remaining)
    print(f"{passes}/{len(HEADS)} revisions passed the three selected workflows")
    print(f"Floo: {credits:.6f} estimated credits, {per_pass(credits, passes)} per pass")
    print(f"Public standard GitHub compute: {seconds}s of CodeQL, $0")
    print(f"Private model: {minutes} minutes, {args.remaining} available, "
          f"${usd:.3f} overage, ${per_pass(usd, passes)} per pass")
