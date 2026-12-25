"""Trace one named check per run. No network access, installs or workflow dispatch."""

import argparse
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path


def stamp(value):
    if not value:
        raise ValueError("missing timestamp")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("expected timestamps with a time zone")
    return result


def attempts(pages, name, step):
    """Read all pages for a single run from gh api --paginate --slurp."""
    jobs = [job for page in pages for job in page["jobs"]]
    if not jobs or any(page["total_count"] != len(jobs) for page in pages):
        raise ValueError("empty or incomplete export")
    if len({job["id"] for job in jobs}) != len(jobs):
        raise ValueError("duplicate job ID")
    if len({(job["run_id"], job["head_sha"]) for job in jobs}) != 1:
        raise ValueError("mixed runs or revisions in export")
    selected = sorted((j for j in jobs if j["name"] == name), key=lambda j: j["run_attempt"])
    if not selected or [j["run_attempt"] for j in selected] != list(range(1, len(selected) + 1)):
        raise ValueError("need exactly one named job per attempt, starting at attempt 1")
    if len(selected) != max(j["run_attempt"] for j in jobs):
        raise ValueError("named check missing from latest attempt")
    rows = []
    for job in selected:
        matching = [s for s in job["steps"] if s["name"] == step]
        if len(matching) != 1 or matching[0]["conclusion"] not in ("success", "failure"):
            raise ValueError("expected one executed test step")
        check = matching[0]
        if job["conclusion"] != check["conclusion"]:
            raise ValueError("job and test differ, investigate setup or cleanup")
        points = list(map(stamp, [job["created_at"], job["started_at"], check["started_at"],
                                 check["completed_at"], job["completed_at"]]))
        if points != sorted(points):
            raise ValueError("out-of-order timestamps")
        gaps = [(b - a).total_seconds() for a, b in zip(points, points[1:])]
        rows.append(dict(job_id=job["id"], attempt=job["run_attempt"], result=job["conclusion"],
                         pre_start_s=gaps[0], before_test_s=gaps[1], test_s=gaps[2], after_test_s=gaps[3]))
    return dict(run_id=jobs[0]["run_id"], sha=jobs[0]["head_sha"], attempts=rows)


def summarize(runs, costs=None):
    if not runs or len({r["run_id"] for r in runs}) != len(runs):
        raise ValueError("missing or duplicate run")
    rows = [a for r in runs for a in r["attempts"]]
    ids = {str(a["job_id"]) for a in rows}
    if len(ids) != len(rows):
        raise ValueError("duplicate job ID across exports")
    passed = sum(r["attempts"][-1]["result"] == "success" for r in runs)
    retried = sum(len(r["attempts"]) > 1 for r in runs)
    out = dict(runs=len(runs), retried_runs=retried, attempts=len(rows), final_passes=passed)
    if costs is not None:
        if not isinstance(costs, dict) or set(costs) != ids:
            raise ValueError("supply one settled charge for each selected job ID")
        charges = [Decimal(str(x)) for x in costs.values() if x is not None]
        if len(charges) != len(rows) or any(not x.is_finite() or x < 0 for x in charges):
            raise ValueError("missing or invalid settled charge")
        total = sum(charges)
        out.update(total_usd=total, usd_per_passing_run=total / passed if passed else None)
    return out


def fixture(side):
    """Ten matched single-job runs. Run 8 fails its test once and is retried."""
    runs, costs = [], {}
    for i in range(1, 11):
        jobs = []
        for n in range(1, 3 if i == 8 else 2):
            failed = i == 8 and n == 1
            status = "failure" if failed else "success"
            job_id = 1000 * side + 10 * i + n
            start = datetime(2026, 1, i, n, tzinfo=timezone.utc)
            wait = (90 if i == 1 else 4) if side == 1 else 8
            runtime = (300 if failed else 60) if side == 1 else 80

            def iso(seconds):
                return (start + timedelta(seconds=seconds)).isoformat()

            jobs.append(dict(id=job_id, run_id=100 * side + i, head_sha=f"{i:040x}",
                             run_attempt=n, name="checks", conclusion=status,
                             created_at=iso(-wait), started_at=iso(0), completed_at=iso(runtime),
                             steps=[dict(name="Unit tests", started_at=iso(10),
                                         completed_at=iso(runtime - 2), conclusion=status)]))
            costs[str(job_id)] = Decimal(runtime) / 1000
        runs.append(attempts([dict(total_count=len(jobs), jobs=jobs)], "checks", "Unit tests"))
    return runs, costs


def replay():
    result = {}
    baseline = None
    for n, side in enumerate(("A", "B"), 1):
        runs, costs = fixture(n)
        signature = [(r["sha"], [a["result"] for a in r["attempts"]]) for r in runs]
        if baseline is not None and baseline != signature:
            raise ValueError("unmatched revisions or outcomes")
        baseline = signature
        result[side] = dict(summary=summarize(runs, costs), first=runs[0], repeat=runs[1],
                            retry=runs[7])
    return result


def load(file):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate JSON key")
        return obj
    return json.loads(file.read_text(), parse_float=Decimal, object_pairs_hook=unique)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exports", nargs="*", type=Path)
    parser.add_argument("--job")
    parser.add_argument("--step")
    parser.add_argument("--costs", type=Path)
    args = parser.parse_args()
    if args.exports:
        if not args.job or not args.step:
            parser.error("provide --job and --step for exports")
        runs = [attempts(load(file), args.job, args.step) for file in args.exports]
        data = dict(summary=summarize(runs, load(args.costs) if args.costs else None), runs=runs)
    elif args.costs or args.job or args.step:
        parser.error("provide a jobs export")
    else:
        data = replay()
    print(json.dumps(data, indent=2, default=str))
