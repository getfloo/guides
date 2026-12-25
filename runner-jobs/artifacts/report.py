"""Pass one small JSON report between jobs. The rehearsal uses local files only."""
import argparse
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

STAGED = Path("out/report.json")
RECEIVED = Path("received/report.json")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(value):
    require(isinstance(value, str) and re.fullmatch("[1-9][0-9]{0,15}", value)
            and int(value) <= 2**53 - 1, "expected one positive numeric ID")
    return value


def identity(env):
    sha = env["GITHUB_SHA"]
    require(re.fullmatch("[0-9a-f]{40}", sha), "expected a full commit SHA")
    return {"sha": sha, "run": number(env["GITHUB_RUN_ID"]),
            "attempt": number(env["GITHUB_RUN_ATTEMPT"])}


def check_counts(data):
    require(isinstance(data, dict) and type(data.get("passed")) is int
            and data["passed"] > 0 and type(data.get("failed")) is int
            and data["failed"] == 0, "expected passing tests and no failures")
    return {"passed": data["passed"], "failed": 0}


def stage(root, source, env):
    # Project only the two allowed counts, never copy the entire results directory.
    values = check_counts(json.loads(source.read_text(encoding="utf-8")))
    dest = root / STAGED
    dest.parent.mkdir()
    dest.write_text(json.dumps(identity(env) | values), encoding="utf-8")
    return dest


def verify(root, env):
    number(env["REPORT_ID"])
    source = root / RECEIVED
    require(source.is_file() and not source.is_symlink(), "missing report")
    data = json.loads(source.read_text(encoding="utf-8"))
    require(data == identity(env) | check_counts(data), "unexpected fields or wrong revision, run or attempt")
    return data["passed"]


def fixture(root, env):
    source = root / ".results" / "summary.json"
    source.parent.mkdir()
    source.write_text(json.dumps({"passed": 3, "failed": 0, "note": "fixture only"}))
    return stage(root, source, env)


def rehearse():
    env = dict(GITHUB_SHA="a"*40, GITHUB_RUN_ID="41", GITHUB_RUN_ATTEMPT="2", REPORT_ID="701")
    with tempfile.TemporaryDirectory() as tmp:
        producer, consumer = Path(tmp)/"producer", Path(tmp)/"consumer"
        producer.mkdir()
        (consumer / RECEIVED.parent).mkdir(parents=True)
        staged = fixture(producer, env)
        number(env["REPORT_ID"])
        shutil.copyfile(staged, consumer / RECEIVED)
        return verify(consumer, env)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["produce", "check-id", "verify", "rehearse"])
    step = parser.parse_args().step
    try:
        if step == "produce":
            fixture(Path.cwd(), os.environ)
        elif step == "check-id":
            number(os.environ["REPORT_ID"])
        else:
            count = rehearse() if step == "rehearse" else verify(Path.cwd(), os.environ)
            print(f"Verified synthetic report (passed={count}, failed=0)")
    except (KeyError, OSError, ValueError, RecursionError):
        raise SystemExit(f"Hold: invalid or missing input for {step}") from None
