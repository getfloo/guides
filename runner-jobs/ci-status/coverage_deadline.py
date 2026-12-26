"""Hold test feedback fixed. Compare two orders for placing coverage offline."""
from argparse import ArgumentParser
from datetime import timedelta

from stagger import RUNS, VCPUS, histogram
from status import read_jobs, replay, stamp

PUSHES = RUNS[1:3]


def window(job, delay=0):
    delta = timedelta(seconds=delay)
    return (stamp(job["started"]) + delta, stamp(job["finished"]) + delta,
            VCPUS[job["label"]], False)


def schedule(rows, limit, newest_first):
    """Reserve the first fitting interval per job, with no preemption."""
    records = {r["run"]: r for r in replay(rows) if r["run"] in RUNS}
    jobs = {(j["run"], j["name"]): j for j in rows
            if j["run"] in RUNS and j["result"] != "skipped"}
    fixed = [window(j) for j in jobs.values() if j["name"] != "coverage"]
    if max(histogram(fixed)) > limit:
        raise ValueError("tests and summaries alone exceed capacity")
    for run in reversed(PUSHES) if newest_first else PUSHES:
        job = jobs[run, "coverage"]
        # After every placed job ends, this coverage job fits by itself.
        bound = max(w[1] for w in fixed) - stamp(job["started"])
        for delay in range(max(0, int(bound.total_seconds())) + 1):
            candidate = window(job, delay)
            if max(histogram(fixed + [candidate])) <= limit:
                fixed.append(candidate)
                break
        else:
            raise ValueError("coverage job cannot fit")
        origin = stamp(jobs[run, "test"]["created"])
        summary = stamp(jobs[run, "pr-check"]["finished"])
        elapsed = max(summary, candidate[1]) - origin
        records[run].update(delay=delay, seconds=int(elapsed.total_seconds()))
    return records


def cost_per_pass(records, event, deadline=None):
    if deadline is not None and event != "push":
        raise ValueError("only pushes run coverage")
    group = [r for r in records.values() if r["event"] == event]
    passes = sum(r["result"] == "success" and
                 (deadline is None or r["seconds"] <= deadline) for r in group)
    total = sum(r["credits"] for r in group)
    return passes, total / passes if passes else None


def price(value):
    return "undefined" if value is None else f"{value:.7f}"


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--deadline", type=int, default=360, help="seconds from test job creation")
    args = parser.parse_args()
    if args.deadline < 1:
        parser.error("deadline must be positive")
    rows = read_jobs()
    print(f"Modeled credits per successful push within {args.deadline}s")
    print("vCPUs  first reservation  finish A/B (s)  on time  credits/pass")
    for limit in (12, 16):
        for newest in (False, True):
            result = schedule(rows, limit, newest)
            a, b = (result[r]["seconds"] for r in PUSHES)
            count, cost = cost_per_pass(result, "push", args.deadline)
            print(f"{limit:5}  {'B' if newest else 'A':17}  {a}/{b}         {count}/2      {price(cost)}")
    for event in ("push", "pull_request"):
        count, cost = cost_per_pass(result, event)
        print(f"{event} without deadline: {count}/2 successful, {price(cost)} modeled credits/pass")
