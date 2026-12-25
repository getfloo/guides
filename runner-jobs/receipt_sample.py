"""Print a synthetic experiment. Coverage IDs and prices are invented."""

import json

REPO = "example/cart"
SCOPE = "checkout-v1, branch mode, threshold 90%"
CHECKS = {"unit": ["empty", "one-item"], "integration": ["paid", "declined"]}


def sample():
    rows, specs = [], []
    for n, sha in enumerate(("a" * 40, "b" * 40)):
        spec = {"sha": sha, "required": {k: list(v) for k, v in CHECKS.items()}}
        specs.append(spec)
        for side, cost in (("baseline", 0.05), ("candidate", 0.04)):
            run_id = 100 + len(rows)
            count = 2 if n == 0 and side == "baseline" else 1
            jobs = []
            spec[side] = dict(run_id=run_id, attempts=count, jobs=jobs)
            for attempt in range(1, count + 1):
                for name, tests in CHECKS.items():
                    jid = 1001 + len(rows)
                    status = "success" if attempt == count else (
                        "failure" if name == "unit" else "cancelled")
                    job = dict(id=jid, head_sha=sha, run_id=run_id, run_attempt=attempt,
                               name=name, conclusion=status)
                    if status == "success":
                        file = "cart.py" if name == "unit" else "pay.py"
                        job["proof"] = dict(
                            job_id=jid, tested_sha=sha, scope=SCOPE,
                            cases=[[test, "passed"] for test in tests],
                            lines=[f"{file}:{x}" for x in (8, 9, 10)],
                            branches=[f"{file}:8->{x}" for x in (9, 10)])
                    jobs.append(job)
                    rows.append(dict(job_id=jid, repo=REPO, name=name, status=status,
                                     label="floo-2vcpu-ubuntu-2404",
                                     queued_at="2026-12-01T00:00:00Z",
                                     started_at="2026-12-01T00:00:05Z",
                                     completed_at="2026-12-01T00:00:45Z",
                                     cost_usd=cost if status == "success" else 0.02))
    # First observation was provisional. The same job appears in the later export.
    early = dict(rows[0], status="running", completed_at=None, cost_usd=0.01)
    return dict(repo=REPO, scope=SCOPE, revisions=specs,
                snapshots=[dict(period={}, jobs=[early]), dict(period={}, jobs=rows)])


if __name__ == "__main__":
    print(json.dumps(sample(), indent=2))
