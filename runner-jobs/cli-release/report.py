"""Reconcile the fixed public release matrix. Python 3.10+, offline."""
import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = "floo-4vcpu-8gib-ubuntu-2404"
PUBLISH = "floo-2vcpu-4gib-ubuntu-2404"
RATES = {BUILD: Decimal("0.005"), PUBLISH: Decimal("0.0025")}
LABELS = {
    "x86_64-unknown-linux-musl": BUILD,
    "aarch64-unknown-linux-musl": BUILD,
    "x86_64-pc-windows-msvc": BUILD,
    "aarch64-apple-darwin": "macos-15",
    "x86_64-apple-darwin": "macos-15",
    "release": PUBLISH,
}
RUNS = {
    "51727004475": ("v2026.12.25", "e2416d86b427f6eeb7d03030453340642975f8b3"),
    "51446201242": ("v2026.12.23", "c27f699b924fce8b57427aaaa233b2036dd91666"),
    "50861735233": ("v2026.12.21", "45ed784155c37e457fbf9999052fcbcb82e1d8be"),
    "49969223459": ("v2026.12.17", "3ea54ff94b925565eeab836d981698849b2c936f"),
    "49896388975": ("v2026.12.16.1", "bfd47f5e4ceeb18a8a7f82ffc89943a68cce9b04"),
    "49821288413": ("v2026.12.16", "0dfc983ba7a97eb23c37f516923d94d9f1a21d2a"),
}


def read_jobs():
    with (HERE / "jobs.csv").open() as source:
        return list(csv.DictReader(source))


def check_assets(names):
    expected = set()
    for target in LABELS.keys() - {"release"}:
        binary = "floo-" + target + (".exe" if "windows" in target else "")
        expected.update((binary, binary + ".sha256", binary + ".sig"))
    if len(names) != len(expected) or set(names) != expected:
        raise ValueError("incomplete, unexpected or duplicate release asset")


def summarize(rows):
    seen = set()
    matrix = {run: {} for run in RUNS}
    for row in rows:
        run, job, target = row["run"], row["job"], row["target"]
        if RUNS.get(run) != (row["tag"], row["sha"]) or row["attempt"] != "1":
            raise ValueError("unexpected run, revision or attempt")
        if not job.isdecimal() or job in seen or target in matrix[run]:
            raise ValueError("invalid job ID or duplicate job or target")
        if LABELS.get(target) != row["label"] or row["result"] != "success":
            raise ValueError("unexpected runner or unsuccessful job")
        start, end = (datetime.strptime(row[k], "%Y-%m-%dT%H:%M:%SZ")
                      for k in ("start", "end"))
        if end <= start:
            raise ValueError("invalid job window")
        matrix[run][target] = (start, end, job)
        seen.add(job)

    lines = []
    estimate = Decimal(0)
    count = 0
    for run, jobs in matrix.items():
        if jobs.keys() != LABELS.keys():
            raise ValueError("missing job")
        last = max(jobs[t][1] for t in jobs.keys() - {"release"})
        gap = int((jobs["release"][0] - last).total_seconds())
        if gap < 0:
            raise ValueError("publication started before build completion")
        lines.append(f"{RUNS[run][0]}   last build to release start: {gap}s")
        for target, label in LABELS.items():
            if label in RATES:
                start, end, job = jobs[target]
                seconds = int((end - start).total_seconds())
                amount = RATES[label] * seconds / 60
                estimate += amount
                count += 1
                lines.append(f"  {job}  {target:27} {seconds:4}s  {amount:.6f}")
    lines.append(f"{count} successful Floo jobs. Job-window estimate: {estimate:.6f} credits")
    return lines


if __name__ == "__main__":
    check_assets((HERE / "assets.txt").read_text().splitlines())
    print("v2026.12.25 asset names complete. No file contents verified.")
    print("GitHub job ID, target, seconds, estimated credits (excludes macOS)")
    print(*summarize(read_jobs()), sep="\n")
