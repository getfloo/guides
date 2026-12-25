"""Compare matched job attempts. Input costs are actual charges in one currency."""

import csv
import json
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path


def number(text):
    if not text:
        raise ValueError("missing amount or duration")
    value = Decimal(text)
    if not value.is_finite() or value < 0:
        raise ValueError("expected a finite nonnegative value")
    return value


def describe(rows):
    passes = sum(row["outcome"] == "pass" for row in rows)
    cost = sum(number(row["cost_usd"]) for row in rows)
    elapsed = sum(number(row["queue_s"]) + number(row["run_s"]) for row in rows)
    runtime = sum(number(row["run_s"]) for row in rows)
    return {
        "attempts": len(rows),
        "passes": passes,
        "charged_usd": cost,
        "cost_per_pass_usd": cost / passes if passes else None,
        "mean_run_s": runtime / len(rows),
        "mean_queue_plus_run_s": elapsed / len(rows),
    }


def compare(rows):
    pairs = defaultdict(set)
    groups = defaultdict(list)
    for row in rows:
        runner, pair = row["runner"].strip(), row["pair"].strip()
        if not runner or not pair or runner in pairs[pair]:
            raise ValueError("missing or duplicate runner in pair")
        if row["cache"] not in ("exact", "miss", "partial", "unknown"):
            raise ValueError("invalid restore status")
        if row["outcome"] not in ("pass", "fail", "cancel"):
            raise ValueError("invalid outcome")
        pairs[pair].add(runner)
        groups[runner].append(row)
    if len(groups) != 2 or any(len(pair) != 2 for pair in pairs.values()):
        raise ValueError("need two runners and both attempts in every pair")

    result = {}
    for name, rows in groups.items():
        buckets = defaultdict(list)
        for row in rows:
            buckets[row["cache"]].append(row)
        known = sum(row["cache"] != "unknown" for row in rows)
        result[name] = {
            **describe(rows),
            "known_restores": known,
            "exact_hit_rate": Decimal(len(buckets.get("exact", ()))) / known if known else None,
            "by_restore": {k: describe(v) for k, v in sorted(buckets.items())},
        }
    return result


if __name__ == "__main__":
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("sample.csv")
    with source.open(newline="", encoding="utf-8") as fp:
        print(json.dumps(compare(csv.DictReader(fp)), indent=2, default=str))
