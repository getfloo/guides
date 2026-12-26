"""Match a successful GitHub.com job and named step to a recent Floo charge."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import re

from report import elapsed

HERE = Path(__file__).resolve().parent


class Hold(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Hold(message)


def positive(value):
    return type(value) is int and value > 0


def match(job, snapshot, job_id, sha, step):
    require(positive(job_id) and positive(job["id"]) and job["id"] == job_id,
            "check the numeric GitHub job ID")
    require(positive(job["run_id"]) and positive(job["run_attempt"]), "missing run or attempt")
    page = re.fullmatch(r"https://github[.]com/([^/?#]+/[^/?#]+)/actions/runs/([0-9]+)/job/([0-9]+)",
                        job["html_url"])
    require(page and int(page[2]) == job["run_id"] and int(page[3]) == job_id,
            "check the GitHub.com job URL")
    require(re.fullmatch("[a-f0-9]{40}", sha) and job["head_sha"] == sha,
            "wrong run head SHA")
    require(job["status"] == "completed" and job["conclusion"] == "success"
            and positive(job["runner_id"]), "need a passing job with a runner assignment")
    tests = [s for s in job["steps"] if s["name"] == step]
    require(step.strip() and len(tests) == 1 and tests[0]["status"] == "completed"
            and tests[0]["conclusion"] == "success", "need one passing step with that name")
    rows = snapshot["jobs"]
    require(isinstance(rows, list) and len(rows) <= 50, "use one recent jobs export")
    hits = [row for row in rows if positive(row["job_id"]) and row["job_id"] == job_id]
    require(len(hits) == 1, "need one matching row, check the org and the newest 50 jobs")
    row = hits[0]
    require(row["repo"].casefold() == page[1].casefold(), "repository mismatch")
    require(row.get("url") in (None, job["html_url"]), "receipt links to a different job")
    require(row["label"].startswith("floo-") and job["labels"] == [row["label"]],
            "use one matching Floo label")
    require(row["status"] == "success" and row["started_at"] and row["completed_at"],
            "wait for the Floo job to finish")
    amount = row["cost_usd"]
    require(type(amount) in (int, Decimal) and Decimal(amount).is_finite() and amount >= 0,
            "need a reported cost, a blank amount is unknown")
    queue = elapsed(row["queued_at"], row["started_at"])
    run = elapsed(row["started_at"], row["completed_at"])
    require(queue is not None and run is not None, "missing timestamps")
    return (f"Job {job_id}, attempt {job['run_attempt']}. Queue {queue:g} s, run {run:g} s. "
            f"Reported USD {amount}.")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", action="store_true", help="use synthetic data")
    parser.add_argument("--github", type=Path, help="one job response")
    parser.add_argument("--floo", type=Path, help="one recent jobs response")
    parser.add_argument("--job-id", type=int)
    parser.add_argument("--sha", help="expected GitHub run head SHA")
    parser.add_argument("--step", help="exact name of a required test step")
    args = parser.parse_args()
    inputs = (args.github, args.floo, args.job_id, args.sha, args.step)
    if args.sample:
        if any(x is not None for x in inputs):
            parser.error("use --sample alone")
        inputs = (HERE / "sample_github_job.json", HERE / "sample.json", 102, "a" * 40, "Test import")
        print("Synthetic example")
    elif any(x is None for x in inputs):
        parser.error("provide --github, --floo, --job-id, --sha and --step")
    github, floo, job_id, sha, step = inputs
    try:
        print(match(load(github), load(floo), job_id, sha, step))
    except (OSError, KeyError, TypeError, UnicodeError, AttributeError, json.JSONDecodeError):
        parser.error("check the two local JSON exports")
    except Hold as exc:
        parser.error(str(exc))
    except ValueError:
        parser.error("check timestamps and number formats")


if __name__ == "__main__":
    main()
