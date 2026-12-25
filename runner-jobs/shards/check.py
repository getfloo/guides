"""Run and verify a fixed 20-way test split. The default is entirely local."""

import argparse
import json
import os
import tempfile
from pathlib import Path

SHARDS = 20
CASES = 1000


def identity():
    return (os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"], os.environ["GITHUB_SHA"])


def name(run, attempt, index):
    return f"report-{run}-{attempt}-{index}"


def ids(index):
    return list(range(index, CASES, SHARDS))


def run_shard(index, output, revision):
    if not 0 <= index < SHARDS:
        raise ValueError("out-of-range shard")
    run, attempt, sha = revision
    # Round-trip a thousand monetary amounts in integer cents across 20 shards.
    cases = ids(index)
    failures = []
    for cents in cases:
        dollars, change = divmod(cents, 100)
        text = f"{dollars}.{change:02d}"
        whole, part = text.split(".")
        if int(whole) * 100 + int(part) != cents or len(part) != 2:
            failures.append(cents)
    output.write_text(json.dumps(dict(run=run, attempt=attempt, sha=sha, shard=index,
                                      cases=cases, failures=failures)))
    if failures:
        raise ValueError(f"failed cases on shard {index}")


def verify(root, revision):
    run, attempt, sha = revision
    expected = {name(run, attempt, i) for i in range(SHARDS)}
    if {p.name for p in root.iterdir()} != expected:
        raise ValueError("missing, extra or stale artifact")
    covered = set()
    for i in range(SHARDS):
        folder = root / name(run, attempt, i)
        if sorted(p.name for p in folder.iterdir()) != ["report.json"]:
            raise ValueError(f"unexpected files in shard {i}")
        report = json.loads((folder / "report.json").read_text())
        if (report["run"], report["attempt"], report["sha"], report["shard"]) != (*revision, i):
            raise ValueError(f"wrong run, attempt, revision or shard in report {i}")
        if report["failures"] != [] or report["cases"] != ids(i):
            raise ValueError(f"failed or incomplete shard {i}")
        covered.update(report["cases"])
    if covered != set(range(CASES)):
        raise ValueError("incomplete coverage")
    return f"{SHARDS} reports, {len(covered)} cases, 0 failures"


def example(root):
    revision = ("101", "1", "a" * 40)
    for i in range(SHARDS):
        folder = root / name(*revision[:2], i)
        folder.mkdir()
        run_shard(i, folder / "report.json", revision)
    return revision


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--shard", type=int)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.shard is not None:
        run_shard(args.shard, Path("report.json"), identity())
    elif args.verify:
        print(verify(args.verify, identity()))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            print(verify(Path(tmp), example(Path(tmp))))
