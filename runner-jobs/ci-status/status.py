"""Offline replay of one UTC day of public getfloo/floo-cli CI runs."""
import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = {"test": "floo-4vcpu-8gib-ubuntu-2404",
          "coverage": "floo-4vcpu-8gib-ubuntu-2404",
          "pr-check": "floo-2vcpu-4gib-ubuntu-2404"}
RATES = {LABELS["test"]: Decimal("0.005"), LABELS["pr-check"]: Decimal("0.0025")}
RUNS = {
    "51695778182": ("push", "e2416d86b427f6eeb7d03030453340642975f8b3"),
    "51721189287": ("pull_request", "c2dc891ae83aa2fb2377a9a1537542e91208c476"),
    "51725984530": ("pull_request", "491ef103936764b231dadf74b91bc58061def99e"),
    "51732204870": ("pull_request", "80fda910fa1c98f834d5efc963342059fc76580b"),
    "51732512103": ("pull_request", "630318f9871df7c06bc676f6c8fe43c0d07883ca"),
    "51733214196": ("pull_request", "1267512f4b5972ea63bb47f1e990c3961c616bd3"),
    "51733400328": ("push", "3110e1087444702095ac2297d0bd4d5fe782f3c0"),
    "51733510783": ("pull_request", "55da41ae3bf3113ee88c9d0319fb4414d83efeac"),
    "51737474216": ("pull_request", "b3e4c570547b7ce29a6e0b6189776d89c0f55162"),
    "51737913004": ("push", "e9f3bd4561c457f7501d7d8d79225211cf0ac789"),
    "51739839318": ("pull_request", "866f9f046f00e72045c36f9ea12bf9a95fbd64cd"),
    "51740024260": ("push", "f83a35f13558c81e8e50b2f6b737f13744e25dc9"),
    "51740068409": ("push", "9a0b04bdb9c1e335ecb9d1b5dd3b85a35bc1cc57"),
    "51740611916": ("pull_request", "12ca4616e292cfc419088ab2894329f80f1a094e"),
    "51779066526": ("pull_request", "090e2692dc89a519f7bc3012d07ddcb04eb2dc0c"),
    "51779581497": ("push", "3dfac5f4a5464712a60e4e18f96fd17b4b00a461"),
}


def read_jobs():
    with (HERE / "jobs.csv").open() as f:
        return list(csv.DictReader(f))


def stamp(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")


def job_seconds(job):
    """Conservative evidence for this interval model, independent of billing."""
    if job["result"] == "skipped":
        return None
    created, start, end = (stamp(job[k]) for k in ("created", "started", "finished"))
    if not created <= start < end:
        raise ValueError("invalid job timestamps")
    if job.get("assigned") != "yes":
        raise ValueError("no positive runner ID")
    steps = job.get("timed_steps")
    if not isinstance(steps, str) or not steps.isdecimal() or int(steps) < 1:
        raise ValueError("no timed step")
    return int((end - start).total_seconds())


def replay(rows):
    groups = {run: {} for run in RUNS}
    seen = set()
    for row in rows:
        run, job, name = row["run"], row["job"], row["name"]
        if RUNS.get(run) != (row["event"], row["head"]) or row["attempt"] != "1":
            raise ValueError("unexpected run, event, head or attempt")
        if not job.isdecimal() or job in seen or name in groups[run]:
            raise ValueError("invalid ID, repeated job or duplicate role")
        if LABELS.get(name) != row["label"]:
            raise ValueError("unknown job or runner label")
        seen.add(job)
        groups[run][name] = row

    output = []
    for run, jobs in groups.items():
        if jobs.keys() != LABELS.keys():
            raise ValueError("missing job, including an expected skip")
        test, check, cov = jobs["test"], jobs["pr-check"], jobs["coverage"]
        event = test["event"]
        if test["result"] not in ("success", "failure", "cancelled"):
            raise ValueError("test did not return a terminal result")
        passed = test["result"] == "success"
        if check["result"] != ("success" if passed else "failure"):
            raise ValueError("summary does not reflect test")
        if cov["result"] not in (("skipped",) if event == "pull_request" else ("success", "failure")):
            raise ValueError("unexpected coverage outcome")
        result = test["result"] if not passed else ("failure" if cov["result"] == "failure" else "success")
        if any(j["workflow_result"] != result for j in jobs.values()):
            raise ValueError("workflow result conflicts with the recorded job results")

        credit_seconds = Decimal(0)
        for job in jobs.values():
            duration = job_seconds(job)
            if duration is not None:
                credit_seconds += RATES[job["label"]] * duration
        origin = stamp(test["created"])
        ready = stamp(check["created"])
        started = stamp(check["started"])
        finished = stamp(check["finished"])
        if ready < stamp(test["finished"]):
            raise ValueError("summary created before test completed")
        latest = max(stamp(j["finished"]) for j in jobs.values() if j["result"] != "skipped")
        output.append(dict(run=run, event=event, result=result, check=check["result"],
                           coverage=cov["result"], before_creation=int((ready-origin).total_seconds()),
                           wait=int((started-ready).total_seconds()), duration=int((finished-started).total_seconds()),
                           tail=int((latest-finished).total_seconds()), credits=credit_seconds / 60))
    return output


def totals(records, event):
    subset = [r for r in records if r["event"] == event]
    cost = sum(r["credits"] for r in subset)
    checks = sum(r["check"] == "success" for r in subset)
    workflows = sum(r["result"] == "success" for r in subset)
    return cost, checks, workflows


if __name__ == "__main__":
    records = replay(read_jobs())
    print("run          event         summary  coverage  before  wait  job  tail  estimated credits")
    for r in records:
        print("{run}  {event:12}  {check:7}  {coverage:8}  {before_creation:6}  "
              "{wait:4}  {duration:3}  {tail:4}  {credits:.6f}".format(**r))
    for event in ("push", "pull_request"):
        cost, checks, workflows = totals(records, event)
        print(f"{event}: {cost:.6f} modeled credits across all results")
        for label, count in (("passing summaries", checks), ("successful workflows", workflows)):
            per = f"{cost/count:.6f}" if count else "undefined"
            print(f"  {count} {label}, {per} credits per pass")
