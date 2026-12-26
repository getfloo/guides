"""Cost per successful coverage job for two pinned workflow definitions."""
import argparse
import csv
from decimal import Decimal
from pathlib import Path

OLD = "36f4088cf3"
NEW = "b405d82a1c"
RATE = Decimal("0.005")
SMALL = Decimal("0.004")
# Pin the job set so a missing failure cannot quietly lower cost per pass.
JOBS = {
    "158821916746": ("51401550077", "c27f699b924fce8b57427aaaa233b2036dd91666", "36f4088cf3"),
    "159601365318": ("51634393491", "ccb7bd3987ff6eb4468118e7ee687ed1f099ac51", "36f4088cf3"),
    "159601548209": ("51634448424", "219050978251cc2825ab471d817078d681540cac", "36f4088cf3"),
    "159621207971": ("51640350723", "936900f946884705bf596608e9c534091e96f1a5", "b405d82a1c"),
    "159621348387": ("51640392735", "082e0ceec39fd27225d2d4ac1e9e0e15ac9e1786", "b405d82a1c"),
    "159650157059": ("51649055240", "19a97b6f8f1db261186b312a70cef04861e4ca63", "b405d82a1c"),
    "159665323358": ("51653578650", "bd962c874da38290610bca4eadafa66a65c0c9a0", "b405d82a1c"),
    "159804961850": ("51695778182", "e2416d86b427f6eeb7d03030453340642975f8b3", "b405d82a1c"),
    "159927413831": ("51733400328", "3110e1087444702095ac2297d0bd4d5fe782f3c0", "b405d82a1c"),
    "159941800971": ("51737913004", "e9f3bd4561c457f7501d7d8d79225211cf0ac789", "b405d82a1c"),
    "159948522586": ("51740024260", "f83a35f13558c81e8e50b2f6b737f13744e25dc9", "b405d82a1c"),
    "159948662296": ("51740068409", "9a0b04bdb9c1e335ecb9d1b5dd3b85a35bc1cc57", "b405d82a1c"),
    "160075649062": ("51779581497", "3dfac5f4a5464712a60e4e18f96fd17b4b00a461", "b405d82a1c"),
}


def read_jobs():
    with Path(__file__).with_name("coverage.csv").open() as source:
        return list(csv.DictReader(source))


def summarize(rows):
    seen = set()
    groups = {key: dict(jobs=0, passes=0, wait=0, job=0, cache=0, install=0, coverage=0)
              for key in (OLD, NEW)}
    for row in rows:
        job = row["job"]
        if job in seen or JOBS.get(job) != (row["run"], row["head"], row["workflow"]):
            raise ValueError("duplicate or unexpected job, revision or workflow")
        seen.add(job)
        if row["label"] != "floo-4vcpu-8gib-ubuntu-2404" or row["attempt"] != "1":
            raise ValueError("wrong runner or attempt")
        outcome = row["install"], row["coverage"], row["result"]
        if outcome not in (("failure", "skipped", "failure"),
                           ("success", "failure", "failure"),
                           ("success", "success", "success")):
            raise ValueError("unexpected sequence of steps")
        if (row["coverage"] == "skipped") != (row["coverage_s"] == ""):
            raise ValueError("only skipped coverage has no duration")
        secs = {k: int(row[k + "_s"]) for k in ("wait", "job", "cache", "install")}
        secs["coverage"] = int(row["coverage_s"] or 0)
        if min(secs.values()) < 0 or secs["job"] <= 0:
            raise ValueError("invalid duration")
        if secs["cache"] + secs["install"] + secs["coverage"] > secs["job"]:
            raise ValueError("steps exceed job window")
        g = groups[row["workflow"]]
        g["jobs"] += 1
        g["passes"] += int(row["result"] == "success")
        for k, value in secs.items():
            g[k] += value
    if seen != JOBS.keys():
        raise ValueError("incomplete sample")
    return groups


def per_pass(seconds, passes, rate):
    return rate * seconds / 60 / passes if passes else None


def scenario(group, extra, passes):
    """Only compare the smaller runner if it preserves all baseline passes."""
    if extra < 0 or not 0 <= passes <= group["jobs"]:
        raise ValueError("invalid additional seconds or pass count")
    if not group["passes"] or passes != group["passes"]:
        return "Unmatched results. Check the same revisions and reports first."
    seconds = group["job"] + extra
    cost = per_pass(seconds, passes, SMALL)
    baseline = per_pass(group["job"], passes, RATE)
    verdict = "lower" if cost < baseline else "equal" if cost == baseline else "higher"
    return f"4 GiB model: {seconds}s, {cost:.6f} credits per pass ({verdict})"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extra-seconds", type=int, default=700)
    parser.add_argument("--passes", type=int, default=9)
    args = parser.parse_args()
    groups = summarize(read_jobs())
    for workflow, group in groups.items():
        price = per_pass(group["job"], group["passes"], RATE)
        value = "undefined" if price is None else f"{price:.6f}"
        print(f"{workflow}: {group['passes']}/{group['jobs']} passed, {value} credits per pass")
        print("  seconds:", {k: group[k] for k in ("wait", "job", "cache", "install", "coverage")})
    try:
        print(scenario(groups[NEW], args.extra_seconds, args.passes))
    except ValueError as error:
        parser.error(str(error))
