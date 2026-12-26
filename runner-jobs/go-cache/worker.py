"""Compare a retained self-hosted worker with moving one workload to Floo."""
import argparse
from datetime import datetime
from decimal import Decimal as D, InvalidOperation
import json
from pathlib import Path

RATE = D("0.007")  # floo-4vcpu-ubuntu-2404, credits per minute
PRO = D(25)  # USD and included credits, extra credits at USD 1 each


def sample():
    return json.loads(Path(__file__).with_name("trunk.json").read_text())


def observed(jobs):
    if len(jobs) != 6 or len({j["run_id"] for j in jobs}) != 6:
        raise ValueError("Expected six distinct workflow runs")
    seconds = hits = received = 0
    for job in jobs:
        if (job["name"] != "build (ubuntu-latest)" or job["labels"] != ["ubuntu-latest"]
                or job["test"] != "success" or job["conclusion"] != "success"):
            raise ValueError("Check the selected test job and its outcome")
        size = job["restored_bytes"]
        if type(size) is not int or size < 0 or job["cache"] != ("exact" if size else "miss"):
            raise ValueError("Inconsistent cache record")
        start, end = (datetime.strptime(job[k], "%Y-%m-%dT%H:%M:%SZ")
                      for k in ("started_at", "completed_at"))
        if end <= start:
            raise ValueError("Invalid job window")
        seconds += int((end - start).total_seconds())
        hits += job["cache"] == "exact"
        received += size
    return seconds, hits, received


def compare(seconds, passes, before, after, unused=None):
    """One month, all attempts. An absent allowance means buying Pro for CI."""
    if type(seconds) is not int or seconds <= 0 or type(passes) is not int or passes <= 0:
        raise ValueError("Use positive total job-seconds and successful job count")
    if any(not value.is_finite() or value < 0 for value in (before, after)):
        raise ValueError("Worker expenses must be finite and nonnegative")
    if unused is not None and (not unused.is_finite() or not 0 <= unused <= PRO):
        raise ValueError("Use 0 to 25 unused Pro credits")
    fee, allowance = (PRO, PRO) if unused is None else (D(0), unused)
    credits = D(seconds) * RATE / 60
    added = fee + max(D(0), credits - allowance)
    avoided = before - after
    ceiling = None if avoided < fee else int((allowance + avoided - fee) * 60 / RATE)
    return added, added / passes, added - avoided, ceiling


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, help="monthly billed seconds across all attempts")
    parser.add_argument("--passes", type=int, help="monthly successful jobs")
    parser.add_argument("--before", type=D, default=D(20), help="current monthly worker USD")
    parser.add_argument("--after", type=D, default=D(0), help="remaining monthly worker USD")
    parser.add_argument("--unused", type=D, help="existing Pro credits left for CI, omit for new Pro")
    try:
        args = parser.parse_args()
        seconds, passes = args.seconds, args.passes
        if seconds is None and passes is None:
            jobs = sample()
            total, hits, size = observed(jobs)
            print(f"Observed: {total} job-seconds, {hits} restores, {size} bytes, {len(jobs)} passes")
            seconds, passes = total * 100, len(jobs) * 100
        added, per_pass, delta, ceiling = compare(seconds, passes, args.before, args.after, args.unused)
    except (InvalidOperation, ValueError) as exc:
        parser.error(str(exc))
    print(f"Model: {seconds} job-seconds, {passes} passes, added Floo USD {added:.2f} "
          f"({per_pass:.6f} per pass), monthly change USD {delta:+.2f}")
    if ceiling is None:
        print("Worker expense removed cannot cover the new fixed cost")
    else:
        print(f"Maximum monthly seconds without increasing cost: {ceiling}")


if __name__ == "__main__":
    main()
