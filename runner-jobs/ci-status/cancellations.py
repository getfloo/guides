"""Contrast public cancelled jobs and the December 25 PR selection model."""
import csv
from decimal import Decimal

from status import HERE, job_seconds, read_jobs, replay, totals

# Keep the mixed historical records separate from the fixed pricing sample.
EXAMPLES = {
    "49700897620": {"153097704740", "153097707232", "153100567990"},
    "49024965978": {"150795238483", "150795239759", "150797630851"},
    "49067773308": {"150934034432", "150934035471", "150936201385"},
    "48863538239": {"150260623250", "150260623520", "150260623608",
                    "150260623613", "150260623735", "150312867135"},
}


def examples():
    with (HERE / "cancelled.csv").open() as source:
        return list(csv.DictReader(source))


def inspect(rows):
    remaining = {run: ids.copy() for run, ids in EXAMPLES.items()}
    findings = {}
    for row in rows:
        run, jid = row["run"], row["job"]
        if (jid not in remaining.get(run, set()) or row["attempt"] != "1"
                or row["workflow_result"] != "cancelled"):
            raise ValueError("unexpected attempt, job or workflow")
        remaining[run].remove(jid)
        try:
            duration = job_seconds(row)
        except ValueError as error:
            findings[jid] = f"hold: {error}"
        else:
            findings[jid] = "skipped" if duration is None else f"{duration}s observed"
    if any(remaining.values()):
        raise ValueError("missing historical jobs")
    return findings


def compare(rows):
    records = replay(rows)
    amount, _, passes = totals(records, "pull_request")
    if not passes:
        raise ValueError("cost per pass undefined")
    cancelled, = [r for r in records if r["event"] == "pull_request" and r["result"] == "cancelled"]
    return amount / passes, (amount - cancelled["credits"]) / passes


if __name__ == "__main__":
    for job, decision in inspect(examples()).items():
        print(job, decision)
    print("These four cancelled workflows have zero workflow passes. Cost per pass undefined.")
    full, omitted = compare(read_jobs())
    print(f"December 25 modeled PR credits/pass: {full:.6f}")
    print(f"Incorrectly dropping the cancelled workflow: {omitted:.6f}")
    alternative = Decimal("0.017")
    print(f"Hypothetical alternative: {alternative} credits/pass")
    if omitted < alternative < full:
        print("Dropping the cancellation reverses the choice.")
