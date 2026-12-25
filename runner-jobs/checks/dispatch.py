"""Check the two jobs in one attempt of the guide's checkout comparison."""
import argparse
from datetime import datetime
import json
import sys

from check import attempt, positive, require

FLOO = "floo-2vcpu-ubuntu-2404"


def timestamp(value):
    require(isinstance(value, str), "missing start or end")
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(stamp.tzinfo is not None, "timestamp lacks an offset")
    return stamp


def compare(pages, run, number, sha, baseline):
    require(isinstance(baseline, str) and baseline.strip() and not baseline.lower().startswith("floo-"),
            "choose a different baseline label")
    names = [f"compare ({label})" for label in (baseline, FLOO)]
    require(isinstance(pages, list) and pages, "missing export")
    jobs = [job for page in pages for job in page["jobs"]]
    if any(job["conclusion"] == "skipped" for job in jobs):
        raise ValueError("skipped job, check repository visibility and the selected ref")
    if any(job["status"] == "queued" for job in jobs):
        raise ValueError("queued job, check labels, repository selection and capacity")
    ids = attempt(pages, run, number, sha, names)
    require(len(jobs) == 2, "expected exactly the guide's two comparison jobs")
    by_id = {job["id"]: job for job in jobs}
    for jid, expected in zip(ids, (baseline, FLOO)):
        job = by_id[jid]
        require(job["labels"] == [expected], "expected one requested label per matrix job")
        require(positive(job["runner_id"]), "no runner assignment recorded")
        require(timestamp(job["started_at"]) <= timestamp(job["completed_at"]),
                "completion before start")
    return ids


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=int)
    parser.add_argument("attempt", type=int)
    parser.add_argument("sha")
    parser.add_argument("--baseline", default="ubuntu-latest")
    args = parser.parse_args()
    try:
        result = compare(json.load(sys.stdin), args.run, args.attempt, args.sha, args.baseline)
    except (KeyError, TypeError, UnicodeError, RecursionError, json.JSONDecodeError):
        sys.exit("Hold: malformed job export")
    except ValueError as exc:
        sys.exit(f"Hold: {exc}")
    print("Completed job IDs (baseline, Floo label):", *result)
    print("Check the runner logs, checkout SHA and Floo receipt before switching.")
