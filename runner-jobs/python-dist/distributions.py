"""Replay a fixed PR sample or compare two trusted, unpacked dist directories."""
import argparse
import csv
from datetime import datetime
from decimal import Decimal
import hashlib
from pathlib import Path

GITHUB = "ubuntu-latest"
RATES = {"floo-2vcpu-ubuntu-2404": Decimal("0.0035"),
         "floo-2vcpu-4gib-ubuntu-2404": Decimal("0.0025")}
COUNTS = {GITHUB: 1, "floo-2vcpu-ubuntu-2404": 3, "floo-2vcpu-4gib-ubuntu-2404": 5}
PACKAGES = ("langchain-floo", "langchain-floo-sandbox")


def manifest(directory):
    """Include every file. Reject unexpected input rather than silently skipping it."""
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("expected a local distribution directory")
    files = {}
    for path in sorted(directory.iterdir()):
        if (path.is_symlink() or not path.is_file() or
                not path.name.endswith((".whl", ".tar.gz")) or not path.stat().st_size):
            raise ValueError(f"unexpected or empty entry: {path.name!r}")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        files[path.name] = digest.hexdigest()
    if not any(name.endswith(".whl") for name in files):
        raise ValueError("expected at least one wheel")
    return files


def compare(left, right):
    if left.samefile(right):
        raise ValueError("use two different directories")
    a, b = manifest(left), manifest(right)
    return [name for name in sorted(a.keys() | b.keys()) if a.get(name) != b.get(name)]


def records():
    with Path(__file__).with_name("builds.csv").open() as stream:
        return list(csv.DictReader(stream))


def summarize(rows):
    """Only for the 18 successful first attempts in builds.csv."""
    if len(rows) != 18 or any(len({r[k] for r in rows}) != 18 for k in ("run", "job", "artifact")):
        raise ValueError("incomplete sample or duplicate identifier")
    result = {}
    for package in PACKAGES:
        subset = [r for r in rows if r["package"] == package]
        if (len(subset) != 9 or len({r["head"] for r in subset}) != 9 or
                len({(r["subtree"], r["steps"]) for r in subset}) != 1):
            raise ValueError("expected nine PR heads with matching package trees and build steps")
        result[package] = (sorted({int(r["size"]) for r in subset}),
                           len({r["digest"] for r in subset}))
        for label, count in COUNTS.items():
            if sum(r["label"] == label for r in subset) != count:
                raise ValueError("unexpected runner mix")
    for label in COUNTS:
        jobs = [r for r in rows if r["label"] == label]
        seconds, waits = 0, []
        for job in jobs:
            created, start, end = (datetime.strptime(job[k], "%Y-%m-%dT%H:%M:%SZ")
                                   for k in ("created", "started", "finished"))
            if job["result"] != "success" or not created <= start < end:
                raise ValueError("sample requires successful jobs with valid timestamps")
            seconds += int((end - start).total_seconds())
            waits.append(int((start - created).total_seconds()))
        cost = RATES[label] * seconds / 60 / len(jobs) if label in RATES else None
        result[label] = (len(jobs), seconds, min(waits), max(waits), cost)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", type=Path, nargs=2, metavar=("BEFORE", "AFTER"))
    args = parser.parse_args()
    if args.compare:
        try:
            differences = compare(*args.compare)
        except (OSError, ValueError) as err:
            parser.error(str(err))
        if differences:
            print("Missing or changed:", repr(differences))
            return 1
        print("Distribution names and SHA-256 digests match.")
        return 0
    report = summarize(records())
    for package in PACKAGES:
        sizes, digests = report[package]
        print(f"{package}: archive sizes {sizes} bytes, {digests} distinct artifact digests")
    for label in COUNTS:
        count, seconds, low, high, cost = report[label]
        price = "unpriced" if cost is None else f"{cost:.7f} modeled credits/pass"
        print(f"{label}: {count} passes, {seconds}s running, {low}-{high}s to start, {price}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
