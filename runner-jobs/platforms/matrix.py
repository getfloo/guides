"""Replay the eight native PCRE2 test jobs in one public ripgrep CI attempt."""
import argparse
import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path

RUN = ("51401418263", "1", "496a9db8afade4e21334133af92fabff15f7cf4e")
LINUX = ("stable", "pinned", "beta", "nightly")
HOSTS = {
    **dict.fromkeys(LINUX, "ubuntu-latest"),
    "win-gnu": "windows-latest",
    "win-msvc": "windows-latest",
    "winaarch64-msvc": "windows-11-arm",
    "macos": "macos-latest",
}
MILLS = {"ubuntu-latest": 6, "windows-latest": 10, "windows-11-arm": 10, "macos-latest": 62}
FLOO = "floo-2vcpu-ubuntu-2404"


def read():
    with Path(__file__).with_name("jobs.csv").open() as f:
        return list(csv.DictReader(f))


def plan(rows, move):
    if not set(move) <= set(LINUX):
        raise ValueError("keep native Windows and macOS tests on matching hosts")
    if len(rows) != len(HOSTS) or {r["variant"] for r in rows} != HOSTS.keys():
        raise ValueError("need all eight distinct variants")
    if len({r["job"] for r in rows}) != len(rows):
        raise ValueError("repeated job")
    retained = baseline = moved_seconds = 0
    for r in rows:
        if (r["run"], r["attempt"], r["revision"]) != RUN:
            raise ValueError("mixed run, attempt or revision")
        case, label = r["variant"], r["label"]
        if HOSTS[case] != label:
            raise ValueError("runner mismatch for " + case)
        setup = "success" if case in LINUX else "skipped"
        if (r["packages"], r["tests"], r["result"]) != (setup, "success", "success"):
            raise ValueError("check setup and test results for " + case)
        start, end = (datetime.strptime(r[k], "%Y-%m-%dT%H:%M:%SZ") for k in ("started", "ended"))
        seconds = int((end - start).total_seconds())
        if seconds <= 0:
            raise ValueError("invalid job window")
        cost = (seconds + 59) // 60 * MILLS[label]
        baseline += cost
        if case in move:
            moved_seconds += seconds
        else:
            retained += cost
    return Decimal(baseline) / 1000, Decimal(retained) / 1000, moved_seconds


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--move", nargs="+", choices=HOSTS, default=LINUX,
                        help="trial variants, defaults to all four Ubuntu tests")
    args = parser.parse_args()
    try:
        before, keep, seconds = plan(read(), args.move)
    except ValueError as exc:
        parser.error(str(exc))
    print("Observed: 8 passing jobs on standard public GitHub runners.")
    print(f"Private estimate with included compute spent: USD {before:.3f} before.")
    print(f"Keep USD {keep:.3f} on GitHub. At most USD {before - keep:.3f} displaced.")
    print(f"Check Ubuntu setup for {', '.join(sorted(set(args.move)))}.")
    print(f"Equal time on {FLOO}: {seconds} s, "
          f"{seconds * Decimal('0.0035') / 60:.6f} credits before plan costs.")
