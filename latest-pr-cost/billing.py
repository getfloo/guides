"""Reconcile two synthetic, one-check workflows at the billing report's grain."""
from collections import defaultdict
from decimal import Decimal as D
from typing import NamedTuple


class Group(NamedTuple):
    date: str  # UTC usage day
    repository: str
    sku: str
    workflow_path: str


class Job(NamedTuple):
    group: Group
    run_id: int
    run_attempt: int
    job_id: int
    pr: int
    head: str
    result: str
    seconds: int


class Charge(NamedTuple):
    group: Group
    quantity: int  # minutes
    gross_amount: D
    discount_amount: D
    net_amount: D


A = Group("2026-10-01", "sample/shop", "actions_linux", ".github/workflows/a.yml")
B = A._replace(workflow_path=".github/workflows/b.yml")
HEADS = {17: "rev-a", 18: "rev-b"}
RATE = D("0.006")
JOBS = [
    Job(A, 101, 1, 1, 17, "rev-a", "cancelled", 20),
    Job(A, 102, 1, 2, 18, "rev-b", "failure", 61),
    Job(A, 102, 2, 3, 18, "rev-b", "success", 31),
    Job(B, 201, 1, 4, 17, "rev-a", "success", 20),
    Job(B, 202, 1, 5, 18, "rev-b", "failure", 60),
    Job(B, 202, 2, 6, 18, "rev-b", "success", 31),
]
# One export. Two legitimate billing rows for A, e.g. different users.
CHARGES = [
    Charge(A, 1, D("0.006"), D("0.006"), D("0")),
    Charge(A, 3, D("0.018"), D("0"), D("0.018")),
    Charge(B, 3, D("0.018"), D("0"), D("0.018")),
]


def reconcile(jobs, charges):
    """Only these two paths, one repo/day/SKU and one run per final PR per path."""
    seen, attempts = {}, {}
    minutes = defaultdict(int)
    for job in jobs:
        key = (job.group.repository, job.run_id, job.run_attempt, job.job_id)
        if key in seen:
            if seen[key] != job:
                raise ValueError("conflicting job observations")
            continue
        seen[key] = job
        if (job.group not in (A, B) or job.pr not in HEADS or job.run_attempt < 1
                or job.result not in {"success", "failure", "cancelled", "never-started"}
                or type(job.seconds) is not int or job.seconds < 0
                or (job.seconds == 0) != (job.result == "never-started")):
            raise ValueError("unexpected job or missing billable duration")
        minutes[job.group] += (job.seconds + 59) // 60
        if job.head != HEADS[job.pr]:
            continue  # older revisions still cost money
        by_attempt = attempts.setdefault((job.group, job.pr), {})
        if job.run_attempt in by_attempt or any(j.run_id != job.run_id for j in by_attempt.values()):
            raise ValueError("expected one required job and one run per final head")
        by_attempt[job.run_attempt] = job

    bills = defaultdict(list)
    for row in charges:
        if (row.group not in (A, B) or row.quantity < 0 or row.discount_amount < 0
                or row.net_amount < 0 or row.gross_amount - row.discount_amount != row.net_amount):
            raise ValueError("unexpected or inconsistent billing row")
        bills[row.group].append(row)

    results = {}
    for group in (A, B):
        passes = 0
        for pr in HEADS:
            runs = attempts.get((group, pr), {})
            if not runs or len(runs) != max(runs):
                raise ValueError("missing final head or attempt")
            passes += runs[max(runs)].result == "success"
        rows = bills[group]
        gross = sum(r.gross_amount for r in rows)
        if (not rows or sum(r.quantity for r in rows) != minutes[group]
                or gross != minutes[group] * RATE):
            raise ValueError(f"unreconciled usage for {group.workflow_path}")
        discount = sum(r.discount_amount for r in rows)
        net = sum(r.net_amount for r in rows)
        results[group] = (minutes[group], gross, discount, net, passes, net / passes if passes else None)
    return results


if __name__ == "__main__":
    print("workflow minutes gross discount net green net/green")
    for arm, row in reconcile(JOBS + JOBS[:1], CHARGES).items():
        minutes, gross, discount, net, passes, ratio = row
        print(arm.workflow_path, minutes, gross, discount, net, f"{passes}/{len(HEADS)}",
              ratio if ratio is not None else "n/a")
