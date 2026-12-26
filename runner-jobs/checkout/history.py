"""Rehearse a clean checkout offline and replay selected Neovim jobs."""
from datetime import datetime
from decimal import Decimal
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

REVISION = "fccbf6028b2cb197d295a64d4f968dfe53d0590f"
RATE = Decimal("0.007")


def rehearse():
    with TemporaryDirectory() as directory:
        base = Path(directory).resolve()
        env = {"PATH": os.environ["PATH"], "HOME": str(base), "LC_ALL": "C",
               "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
               "GIT_ALLOW_PROTOCOL": "file", "GIT_TERMINAL_PROMPT": "0",
               "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
               "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
        if "SYSTEMROOT" in os.environ:
            env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]

        def git(folder, *args):
            cmd = ["git", "-c", "user.name=Fixture", "-c", "user.email=ci@example.invalid"]
            return subprocess.check_output(cmd + list(args), cwd=folder, env=env,
                                           text=True, stderr=subprocess.PIPE).strip()

        source = base / "origin"
        git(base, "init", "-q", str(source))
        for version in ("release", "next"):
            (source / "input.txt").write_text(version + "\n")
            git(source, "add", "input.txt")
            git(source, "commit", "-qm", version)
            if version == "release":
                git(source, "tag", "-a", "v1.0", "-m", version)

        result = {}
        for name, options in (("shallow", ["--depth=1"]), ("full", [])):
            target = base / name
            git(base, "clone", "-q", *options, source.as_uri(), str(target))
            result[name] = {
                "head": git(target, "rev-parse", "HEAD"),
                "tree": git(target, "rev-parse", "HEAD^{tree}"),
                "description": git(target, "describe", "--first-parent", "--always"),
            }
        return result


def sample():
    return json.loads(Path(__file__).with_name("jobs.json").read_text())


def utc(stamp):
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")


def replay(rows):
    tests = {160386576417: "oldtest", 160386576438: "unittest", 160386576476: "functionaltest"}
    if len(rows) != 4 or {r["id"] for r in rows} != set(tests) | {160464687485}:
        raise ValueError("Unexpected job selection")
    seconds = 0
    for row in rows:
        if row["head_sha"] != REVISION or row["conclusion"] != "success":
            raise ValueError("Expected successful jobs at the pinned revision")
        start, end = utc(row["started_at"]), utc(row["completed_at"])
        if not start <= utc(row["checkout_start"]) < utc(row["checkout_end"]) <= end:
            raise ValueError("Invalid checkout window")
        if row["id"] in tests:
            if (row["run_id"] != 51876816855 or row["labels"] != ["ubuntu-24.04"]
                    or row["checkout_depth"] != 1 or not row["removed_git"]
                    or row["passed_steps"] != ["Build", tests[row["id"]], "Install"]
                    or row["version"] != "v0.14.0-dev"):
                raise ValueError("Test checkout or output changed")
            seconds += int((end - start).total_seconds())
        elif (row["run_id"] != 51901136170 or row["labels"] != ["ubuntu-22.04"]
              or row["checkout_depth"] != 0 or row["removed_git"]
              or "Export version" not in row["passed_steps"]
              or row["version"] != "v0.14.0-dev-119+g" + REVISION[:10]):
            raise ValueError("Nightly checkout or version changed")
    return seconds, seconds * RATE / 60 / len(tests)


def main():
    result = rehearse()
    shallow, full = result["shallow"], result["full"]
    if any(shallow[key] != full[key] for key in ("head", "tree")):
        raise ValueError("Different source inputs")
    if not shallow["head"].startswith(shallow["description"]) or not full["description"].startswith("v1.0-1-g"):
        raise ValueError("Unexpected Git description")
    print("Local fixture: same commit and tree, depth 1 gives a short SHA, full includes v1.0")
    seconds, credits = replay(sample())
    print(f"Three selected Linux tests: {seconds} job-seconds, "
          f"{credits:.6f} modeled credits per successful job")
    print("Nightly excluded. The overall test workflow failed.")


if __name__ == "__main__":
    main()
