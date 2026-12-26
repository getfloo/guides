"""Replay package jobs offline or check two runs-on values against one split."""
import argparse
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path

FLOO = "floo-2vcpu-4gib-ubuntu-2404"
GITHUB = "ubuntu-latest"
BUILD = ("${{ github.event_name == 'pull_request' && "
         "github.event.pull_request.head.repo.full_name == github.repository && "
         "'floo-2vcpu-4gib-ubuntu-2404' || 'ubuntu-latest' }}")
PR_PAIRS = {
    "71892323e34e0a8bd517c1a7bd78af924e87f748": (49073090061, 49073090050),
    "21619720af737fec0321ad334a7096c273bd46dd": (49073608680, 49073608702),
}
FILES = ("langchain-floo-sandbox.yml", "langchain-floo.yml")
TAG = 47167446675


def records():
    return json.loads(Path(__file__).with_name("python_jobs.json").read_text())


def elapsed(job):
    a, b = (datetime.strptime(job[k], "%Y-%m-%dT%H:%M:%SZ")
            for k in ("started_at", "completed_at"))
    if b <= a or job["conclusion"] != "success":
        raise ValueError("expected a completed job with positive duration")
    return int((b - a).total_seconds())


def replay(rows):
    expected = {run: (head, file) for head, runs in PR_PAIRS.items()
                for run, file in zip(runs, FILES)}
    expected[TAG] = ("1652c98d21df02952babc71af0c7f4d87cc4a574", FILES[1])
    seen = set()
    seconds = 0
    for row in rows:
        run = row["run"]
        if (expected.pop(run, None) != (row["head"], row["workflow"]) or
                row["attempt"] != 1 or row["event"] != ("push" if run == TAG else "pull_request")):
            raise ValueError("unexpected run, head, file, event or attempt")
        jobs = row["jobs"]
        if set(jobs) != {"build", "publish"}:
            raise ValueError("missing or extra job")
        for job in jobs.values():
            if job["id"] in seen:
                raise ValueError("repeated job ID")
            seen.add(job["id"])
        build, publish = jobs["build"], jobs["publish"]
        if build["completed_actions"] != ["actions/upload-artifact"]:
            raise ValueError("missing artifact upload")
        duration = elapsed(build)
        if run == TAG:
            if (build["labels"] != [GITHUB] or publish["labels"] != [GITHUB] or
                    publish["completed_actions"] != ["actions/download-artifact",
                                                     "pypa/gh-action-pypi-publish"]):
                raise ValueError("unexpected tag runner or publication steps")
            tag_seconds = duration + elapsed(publish)
        else:
            if (build["labels"] != [FLOO] or publish["conclusion"] != "skipped" or
                    publish["completed_actions"]):
                raise ValueError("expected a Floo build and skipped publication")
            seconds += duration
    if expected:
        raise ValueError("incomplete comparison")
    return seconds, Decimal("0.0025") * seconds / 60, tag_seconds


def check_labels(source):
    # Exact template check only. Do not interpret arbitrary Actions expressions.
    jobs = source["jobs"]
    if jobs["build"]["runs-on"] != BUILD or jobs["publish"]["runs-on"] != GITHUB:
        raise ValueError("runs-on values differ from the split example")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", type=Path, help="check a local workflow with PyYAML")
    args = parser.parse_args()
    seconds, credits, release = replay(records())
    print(f"4 PR builds: {seconds}s, {credits:.6f} estimated credits, 4 publish skips")
    print(f"Earlier GitHub tag build and publish: {release}s across two jobs")
    if args.workflow:
        import yaml

        try:
            check_labels(yaml.load(args.workflow.read_bytes(), Loader=yaml.BaseLoader))
        except (KeyError, ValueError, TypeError, yaml.YAMLError):
            parser.error("expected build and publish with the exact example labels")
        print("Both runs-on values match. Triggers, permissions and artifact contents unchecked.")
