"""Build two synthetic, complete seven-day ledgers. Never calls a provider."""
import json


def period(current):
    start, end = ("2026-12-08", "2026-12-15") if current else ("2026-12-01", "2026-12-08")
    header = dict(scope="demo", snapshot="closed-" + end, start=start, end=end)

    def row(job, repo, workflow, amount, outcome="success"):
        started = amount is not None
        return dict(job_id=(100 if current else 0) + job, repo_id=repo, workflow_id=workflow,
                    outcome=outcome, started=started, period_usd_micros=amount,
                    meter="settled" if started else "no_runner")

    recent = [row(i, 1, 10, 10_000) for i in range(1, 51)]
    older = [row(51, 2, 20, 200_000, "failure") if current else row(51, 1, 10, 200_000)]
    if current:
        older.append(row(52, 2, 20, None, "cancelled"))
    return dict(**header, page_count=2, row_count=len(recent)+len(older),
                total_usd_micros=700_000, unattributed_usd_micros=0,
                pages=[dict(**header, number=1, rows=recent), dict(**header, number=2, rows=older)])


def sample():
    return {"prior": period(False), "current": period(True)}


if __name__ == "__main__":
    print(json.dumps(sample()))
