"""Local demonstration of an observer for the latest default-branch dev deploy."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re


def decide(expected, read_state, smoke):
    """Trusted callbacks return normalized fields. Never release or roll back here."""
    audit = {}

    def finish(reason):
        audit["at"] = datetime.now(timezone.utc).isoformat()
        audit["decision"] = reason
        return audit

    if not isinstance(expected, dict):
        return finish("invalid target")
    keys = ("repo", "workflow", "job", "sha", "app", "deploy")
    if any(not isinstance(expected.get(k), str) or not expected[k].strip() for k in keys):
        return finish("invalid target")
    if not re.fullmatch("[0-9a-f]{40}", expected["sha"]) or expected["sha"] == "0"*40:
        return finish("invalid target")
    for k in ("run", "attempt"):
        if type(expected.get(k)) is not int or expected[k] <= 0:
            return finish("invalid target")
    target = {k: expected[k] for k in (*keys, "run", "attempt")}
    audit["target"] = target
    required = dict(target, env="dev", branch_head=target["sha"],
                    job_sha=target["sha"], deploy_sha=target["sha"],
                    job_status="completed", job_result="success",
                    test_step="success", deploy_status="live")
    del required["sha"]  # Compare each independent observation with the target SHA.
    # Each read refreshes the branch, latest attempt and current deploy.
    try:
        for phase in ("before", "after"):
            state = read_state()
            if not isinstance(state, dict):
                return finish("missing " + phase)
            audit[phase] = {k: state.get(k) for k in required}
            for key, value in required.items():
                if type(state.get(key)) is not type(value) or state[key] != value:
                    return finish(f"hold {phase} {key}")
            if phase == "before":
                # App-owned GET /quote?units=2 returns its build SHA and a known total.
                status, body = smoke()
                audit["http"] = status
                if type(status) is not int or status != 200 or not isinstance(body, dict):
                    return finish("hold response")
                audit["served_sha"] = body.get("sha")
                if audit["served_sha"] != target["sha"]:
                    return finish("hold served_sha")
                cents = body.get("cents")
                audit["cents"] = cents if type(cents) is int else None
                if type(cents) is not int or cents != 700:
                    return finish("hold total")
    except (OSError, ValueError, TypeError, KeyError, StopIteration):
        return finish("observation unavailable")
    return finish("pass")


def sample():
    sha = "a"*40
    expected = dict(repo="example/shop", workflow="ci.yml", job="test",
                    sha=sha, app="shop", deploy="dev-41", run=27, attempt=1)
    state = dict(expected, env="dev", branch_head=sha, job_sha=sha, deploy_sha=sha,
                 job_status="completed", job_result="success", test_step="success",
                 deploy_status="live")
    del state["sha"]
    return expected, state, (200, {"sha": sha, "cents": 700})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["healthy", "failed", "wrong-build", "new-push", "bad-quote"])
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    target, first, reply = sample()
    last = first.copy()
    if args.case == "failed":
        first["deploy_status"] = "failed"
    elif args.case == "wrong-build":
        reply[1]["sha"] = "b"*40
    elif args.case == "new-push":
        last["branch_head"] = "c"*40
    elif args.case == "bad-quote":
        reply[1]["cents"] = 0
    audit = decide(target, iter([first, last]).__next__, lambda: reply)
    with args.receipt.open("x") as out:
        json.dump(audit, out, indent=2)
        out.write("\n")
    print(args.case, audit["decision"])
    return int(audit["decision"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
