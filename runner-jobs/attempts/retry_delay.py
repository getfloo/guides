"""Time one named check from creation to first pass, including gaps between jobs."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from trace import attempts, load, stamp


def measure(pages, job_name, step, final_attempt):
    run = attempts(pages, job_name, step)
    rows = run["attempts"]
    if len(rows) != final_attempt:
        raise ValueError("export differs from the final attempt number")
    jobs = {job["id"]: job for page in pages for job in page["jobs"]}
    end = None
    gap_s = 0
    first_pass = None
    for row in rows:
        job = jobs[row["job_id"]]
        created = stamp(job["created_at"])
        if end is None:
            first = created
        elif created < end:
            raise ValueError("overlapping attempts")
        else:
            gap_s += (created - end).total_seconds()
        end = stamp(job["completed_at"])
        if row["result"] == "success":
            first_pass = row["attempt"]
            break

    counted = rows[:first_pass]
    phases = {key: sum(row[key] for row in counted)
              for key in ("pre_start_s", "before_test_s", "test_s", "after_test_s")}
    return dict(run_id=run["run_id"], sha=run["sha"], first_pass_attempt=first_pass,
                time_to_pass_s=(end - first).total_seconds() if first_pass else None,
                observed_through_attempt=len(counted), between_jobs_s=gap_s, **phases)


def sample(run_id, test_s, gap_s):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    jobs = []
    for n, result in enumerate(("failure", "success"), start=1):
        def iso(seconds):
            return (start + timedelta(seconds=seconds)).isoformat()

        jobs.append(dict(id=run_id * 10 + n, run_id=run_id, head_sha="a" * 40,
                         name="checks", run_attempt=n, conclusion=result,
                         created_at=iso(0), started_at=iso(5), completed_at=iso(test_s + 10),
                         steps=[dict(name="Unit tests", conclusion=result, started_at=iso(9),
                                     completed_at=iso(test_s + 9))]))
        start += timedelta(seconds=test_s + 10 + gap_s)
    return [dict(total_count=len(jobs), jobs=jobs)]


def replay():
    return {name: measure(sample(i, test, gap), "checks", "Unit tests", 2)
            for i, (name, test, gap) in enumerate(
                [("A", 20, 240), ("B", 40, 15), ("A_with_15s_gap", 20, 15)], start=1)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", nargs="?", type=Path)
    parser.add_argument("--job")
    parser.add_argument("--step")
    parser.add_argument("--final-attempt", type=int)
    args = parser.parse_args()
    if args.export:
        if not args.job or not args.step or not args.final_attempt:
            parser.error("supply --job, --step and --final-attempt")
        data = measure(load(args.export), args.job, args.step, args.final_attempt)
    elif any(x is not None for x in (args.job, args.step, args.final_attempt)):
        parser.error("supply a jobs export")
    else:
        data = replay()
    print(json.dumps(data, indent=2))
