"""Compare two complete, reconciled workflow ledgers. This is an example input format."""
from collections import defaultdict
from datetime import date
import json
import sys


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def integer(value, minimum=0):
    return type(value) is int and value >= minimum


def summarize(period):
    pages = period["pages"]
    check(isinstance(pages, list) and integer(period["page_count"], 1)
          and len(pages) == period["page_count"], "missing page")
    totals = defaultdict(int)
    seen = set()
    before_start = 0
    for number, page in enumerate(pages, 1):
        check(integer(page["number"]) and page["number"] == number, "page order or gap")
        for key in ("scope", "start", "end", "snapshot"):
            check(isinstance(period[key], str) and period[key].strip()
                  and page[key] == period[key], "mixed scope, period or snapshot")
        check(isinstance(page["rows"], list), "invalid page")
        for row in page["rows"]:
            job = row["job_id"]
            check(integer(job, 1) and job not in seen, "missing or duplicate job ID")
            seen.add(job)
            identity = (row["repo_id"], row["workflow_id"])
            check(all(integer(i, 1) for i in identity), "missing workflow identity")
            cost = row["period_usd_micros"]
            if row["started"] is False:
                check(row["outcome"] == "cancelled" and cost is None
                      and row["meter"] == "no_runner", "unconfirmed non-start")
                before_start += 1
                continue
            check(row["started"] is True and row["outcome"] in
                  ("success", "failure", "cancelled", "timed_out"), "unfinished or unknown job")
            check(row["meter"] == "settled" and integer(cost), "missing or unsettled charge")
            totals[identity] += cost
    check(integer(period["row_count"]) and len(seen) == period["row_count"], "row count mismatch")
    check(integer(period["unattributed_usd_micros"]) and period["unattributed_usd_micros"] == 0,
          "unattributed spend")
    check(integer(period["total_usd_micros"]) and sum(totals.values()) == period["total_usd_micros"],
          "charges do not reconcile")
    return totals, before_start


def compare(data):
    older, newer = data["prior"], data["current"]
    check(older["scope"] == newer["scope"], "different authorized scope")
    start, middle, end = map(date.fromisoformat, (older["start"], older["end"], newer["end"]))
    check(older["end"] == newer["start"] and start < middle < end
          and middle - start == end - middle, "need adjacent equal UTC windows")
    left, n = summarize(older)
    right, m = summarize(newer)
    rows = [(key, left[key], right[key]) for key in sorted(set(left) | set(right))]
    return rows, (n, m)


def usd(micros):
    dollars, fraction = divmod(abs(micros), 1_000_000)
    return f"{'-' if micros < 0 else ''}${dollars}.{fraction:06}"


if __name__ == "__main__":
    try:
        rows, nonstarts = compare(json.load(sys.stdin))
    except (KeyError, TypeError, ValueError, RecursionError) as error:
        reason = str(error) if type(error) is ValueError else "invalid ledger"
        sys.exit("Hold: " + reason)
    print("repo/workflow   prior   current   change")
    for (repo, workflow), a, b in rows:
        print(f"{repo}/{workflow}", usd(a), usd(b), usd(b-a))
    print("Total", usd(sum(r[1] for r in rows)), usd(sum(r[2] for r in rows)))
    print("Cancelled before start (prior, current):", *nonstarts)
