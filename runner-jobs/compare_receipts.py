"""Compare a fixed cohort of full reruns to Floo receipts and CI evidence."""

import json
import re
import sys
from decimal import Decimal
from pathlib import Path

from report import report

SIDES = ("baseline", "candidate")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def names(values):
    require(isinstance(values, list) and values and
            all(isinstance(x, str) and x.strip() for x in values), "empty evidence")
    require(len(set(values)) == len(values), "duplicate evidence")
    return frozenset(values)


def identity(job, revision, expected, scope):
    proof = job["proof"]
    require(proof["job_id"] == job["id"] and proof["tested_sha"] == revision,
            "report belongs to another job or checkout")
    require(proof["scope"] == scope, "measurement settings changed")
    cases = proof["cases"]
    require(names([test for test, result in cases]) == names(expected), "test selection changed")
    require(all(result == "passed" for test, result in cases), "test missing a pass")
    return names(proof["lines"]), names(proof["branches"])


def compare(data):
    # The org period is never a substitute for an individual job charge.
    receipts = {}
    for snapshot in data["snapshots"]:
        require(len(snapshot["jobs"]) <= 50, "expected one recent jobs response")
        for raw, row in zip(snapshot["jobs"], report(snapshot)["recent_jobs"], strict=True):
            require(type(row["job_id"]) is int and row["job_id"] > 0, "invalid receipt ID")
            receipts[row["job_id"]] = dict(row, name=raw["name"])

    repo, scope = data["repo"], data["scope"]
    require(isinstance(repo, str) and repo.strip() and isinstance(scope, str) and scope.strip(),
            "missing repository or measurement settings")
    specs = data["revisions"]
    names([spec["sha"] for spec in specs])
    seen_runs, seen_jobs = set(), set()
    totals = {side: Decimal(0) for side in SIDES}
    passed = {side: [] for side in SIDES}
    details = []
    for spec in specs:
        revision, checks = spec["sha"], spec["required"]
        head = spec.get("head_sha", revision)
        require(all(re.fullmatch("[a-f0-9]{40}", sha) for sha in (head, revision)),
                "invalid revision")
        require(isinstance(checks, dict), "expected named checks")
        names(list(checks))
        for tests in checks.values():
            names(tests)
        evidence = {}
        for side in SIDES:
            run = spec[side]
            rid, count = run["run_id"], run["attempts"]
            require(type(rid) is int and rid > 0 and rid not in seen_runs, "invalid or reused run")
            seen_runs.add(rid)
            require(type(count) is int and count > 0 and len(run["jobs"]) == count * len(checks),
                    "missing or extra jobs, supply full attempts")
            keys = set()
            final = {}
            for job in run["jobs"]:
                jid, attempt, name = job["id"], job["run_attempt"], job["name"]
                result = job["conclusion"]
                require(job["head_sha"] == head, "run head changed")
                require(job["run_id"] == rid and type(jid) is int and jid > 0 and jid not in seen_jobs,
                        "wrong run or reused job ID")
                seen_jobs.add(jid)
                require(type(attempt) is int and 1 <= attempt <= count and name in checks
                        and (attempt, name) not in keys, "unexpected check or attempt")
                keys.add((attempt, name))
                require(result in ("success", "failure", "cancelled", "skipped", "timed_out"),
                        "incomplete or unsupported result")
                receipt = receipts.get(jid)
                require(receipt and receipt["repo"] == repo and receipt["name"] == name
                        and receipt["status"] == result,
                        f"missing or unmatched receipt for {jid}")
                require(receipt["bucket"] == "completed", f"unpriced or incomplete job {jid}")
                cost = receipt["cost_usd"]
                totals[side] += cost
                details.append((side, jid, name, result, cost))
                if attempt == count and result == "success":
                    final[name] = identity(job, revision, checks[name], scope)
            if final.keys() == checks.keys():
                passed[side].append(revision)
                evidence[side] = final
        if len(evidence) == 2:
            require(evidence["baseline"] == evidence["candidate"], "covered lines or branches changed")

    return dict(jobs=details, total=totals, passed=passed,
                per_pass={s: totals[s] / len(passed[s]) if passed[s] else None for s in SIDES},
                comparable=all(len(passed[s]) == len(specs) for s in SIDES))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Supply one comparison JSON file")
    try:
        source = sys.stdin.read() if sys.argv[1] == "-" else Path(sys.argv[1]).read_text()
        data = json.loads(source, parse_float=Decimal)
        result = compare(data)
    except (KeyError, TypeError, ArithmeticError, ValueError, OSError) as exc:
        raise SystemExit(f"Hold comparison: {exc}")
    for side, jid, name, status, cost in result["jobs"]:
        print(f"{side} job {jid} {name} {status} ${cost:f}")
    for side in SIDES:
        unit = result["per_pass"][side]
        price = f"${unit:.4f}" if result["comparable"] else "withheld"
        print(f'{side}: ${result["total"][side]:f}, {len(result["passed"][side])} passing, {price} per pass')
    if not result["comparable"]:
        raise SystemExit("Hold comparison: require every revision to pass on both sides")
    print("Matched revisions, required tests, covered lines and branches")
