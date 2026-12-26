"""Replay selected public Homebrew jobs. No network access or workflow changes."""
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path

RATE = Decimal("0.007")
PR_HEAD = "6d4c144654868c4e6886accc75cd648834d2f485"
GROUP = "7b69e9a0f4a13f3dbf03e3174e532f2415bc285a"
STEP = "Run brew tests"
LANES = {f"tests ({lane}, {i}/2)": lane for lane in ("Linux", "online") for i in (1, 2)}


def snapshot():
    return json.loads(Path(__file__).with_name("merge_queue.json").read_text())


def utc(stamp):
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")


def replay(data):
    """Compare PR plus queue work per successful queue test in each selected pair."""
    pr = data["pr"]
    left, right = data["pr_checkout"], data["queue_checkout"]
    parents = [pr["base_sha"], PR_HEAD]
    if (pr["head_sha"] != PR_HEAD or pr["merge_commit_sha"] != GROUP
            or right["sha"] != GROUP or left["sha"] == right["sha"]
            or left["parents"] != parents or right["parents"] != parents
            or not left["tree"] or left["tree"] != right["tree"]):
        raise ValueError("Expected the same tree and parents for this PR and queue commit")
    expected = [(51835411076, "pull_request", 1, PR_HEAD),
                (51835411076, "pull_request", 2, PR_HEAD),
                (51841336603, "merge_group", 1, GROUP)]
    if len(data["attempts"]) != len(expected):
        raise ValueError("Missing or unexpected attempt")
    totals = {lane: {"pull_request": 0, "merge_group": 0, "passes": 0}
              for lane in ("Linux", "online")}
    original = {}
    ids = set()
    for attempt, identity in zip(data["attempts"], expected):
        event = attempt["event"]
        if ((attempt["id"], event, attempt["run_attempt"], attempt["head_sha"]) != identity
                or attempt["path"] != ".github/workflows/tests.yml"):
            raise ValueError("Unexpected run, event, attempt, revision or workflow")
        jobs = attempt["jobs"]
        if len(jobs) != len(LANES) or {j["name"] for j in jobs} != set(LANES):
            raise ValueError("Expected both shards of each pair")
        boundary = utc(attempt["run_started_at"])
        for job in jobs:
            name = job["name"]
            lane = LANES[name]
            label = "ubuntu-24.04" if lane == "Linux" else "ubuntu-latest"
            if job["id"] in ids or job["label"] != label:
                raise ValueError("Duplicate ID or different runner")
            ids.add(job["id"])
            start, end = utc(job["started_at"]), utc(job["completed_at"])
            if end <= start:
                raise ValueError("Bad job window")
            window = (start, end, job["conclusion"], job[STEP])
            if start < boundary:
                if (attempt["run_attempt"] != 2 or end > boundary
                        or window != original.get(name) or job["conclusion"] != "success"):
                    raise ValueError("Unmatched prior execution")
                continue
            if event == "pull_request" and attempt["run_attempt"] == 1:
                original[name] = window
            totals[lane][event] += int((end - start).total_seconds())
            if event == "merge_group" and job["conclusion"] == job[STEP] == "success":
                totals[lane]["passes"] += 1
    return totals


def per_pass(row):
    if not row["passes"]:
        return None
    seconds = row["pull_request"] + row["merge_group"]
    return seconds * RATE / 60 / row["passes"]


def main():
    for name, row in replay(snapshot()).items():
        cost = per_pass(row)
        price = "unavailable" if cost is None else f"{cost:.6f}"
        print(f"{name}: {row['pull_request']} PR + {row['merge_group']} queue job-seconds, "
              f"{row['passes']}/2 queue test steps passed, "
              f"modeled credits per queue pass: {price}")


if __name__ == "__main__":
    main()
