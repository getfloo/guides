"""Replay four public jobs. Optional source check reads pinned YAML without running it."""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHA = "e2416d86b427f6eeb7d03030453340642975f8b3"
CHECKOUT = "actions/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09"
JOBS = {
    "test": ("ci.yml", 51695778182, 159804962225),
    "pr-check": ("ci.yml", 51695778182, 159806251621),
    "cut": ("cut-release.yml", 51726974201, 159906806467),
    "release": ("release.yml", 51727004475, 159908759161),
}


def records():
    return json.loads((HERE / "dec25.json").read_text())


def check_source(directory, record):
    import yaml  # Optional, only for checking the original files.

    data = (directory / record["file"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError("source differs from pinned version")
    source = yaml.load(data, Loader=yaml.BaseLoader)
    role = record["job"]["name"]
    job = source["jobs"][role]
    selected = {k: job[k] for k in ("runs-on", "permissions", "environment") if k in job}
    selected["steps"] = [s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@")]
    if record["workflow"] != {"permissions": source["permissions"], "jobs": {role: selected}}:
        raise ValueError("workflow fields differ from source")


def describe(record):
    job = record["job"]
    role = job["name"]
    if (JOBS.get(role) != (record["file"], job["run_id"], job["id"]) or
            job["head_sha"] != SHA or job["run_attempt"] != 1 or job["conclusion"] != "success"):
        raise ValueError("unexpected workflow, job, revision, attempt or outcome")
    workflow = record["workflow"]
    spec = workflow["jobs"][role]
    if job["labels"] != [spec["runs-on"]]:
        raise ValueError("label mismatch")
    # Job-level permissions replace the workflow mapping. Actual grants can differ.
    permissions = spec.get("permissions", workflow["permissions"])
    checkout = "none"
    expected = []
    if spec["steps"]:
        step, = spec["steps"]
        if step["uses"] != CHECKOUT:
            raise ValueError("check the pinned checkout version")
        value = step.get("with", {}).get("persist-credentials", "default true")
        if value not in ("default true", "true", "false"):
            raise ValueError("expected literal checkout setting")
        checkout = value
        expected = ["Run " + CHECKOUT, "Post Run " + CHECKOUT]
    if job["steps"] != [{"name": name, "conclusion": "success"} for name in expected]:
        raise ValueError("checkout steps differ from expected run")
    return dict(role=role, label=spec["runs-on"], requested=permissions,
                environment=spec.get("environment"), persist=checkout, post=bool(expected))


def replay(rows, directory=None):
    result = [describe(row) for row in rows]
    if sorted(r["role"] for r in result) != sorted(JOBS):
        raise ValueError("expected exactly four roles")
    if directory is not None:
        for row in rows:
            check_source(directory, row)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflows", type=Path, help="check pinned workflow files using PyYAML")
    args = parser.parse_args()
    for item in replay(records(), args.workflows):
        print(json.dumps(item))
