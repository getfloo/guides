"""Compare overlapping push and PR jobs from a saved, normalized public sample."""

import argparse
from decimal import Decimal
import json
from pathlib import Path
import re

from trace import load, stamp


def summarize(rows, charges=None):
    by_change = {}
    runs, jobs = set(), set()
    for row in rows:
        pr, run, job = row["pr"], row["run"], row["job"]
        if any(type(n) is not int or n <= 0 for n in (pr, run, job)):
            raise ValueError("invalid identifier")
        if run in runs or job in jobs:
            raise ValueError("duplicate run or job")
        runs.add(run)
        jobs.add(job)
        pair = by_change.setdefault(pr, {})
        event = row["event"]
        if event not in ("push", "pull_request") or event in pair:
            raise ValueError("expected one push and one pull_request per PR")
        if any(not re.fullmatch("[a-f0-9]{40}", row[k]) for k in ("head", "checkout", "tree")):
            raise ValueError("missing commit or tree identity")
        created, started, ended = (stamp(row[k]) for k in ("created", "started", "ended"))
        duration = (ended - started).total_seconds()
        steps = row["steps"]
        if created > started or duration <= 0:
            raise ValueError("invalid job interval")
        if (not steps or any(type(s) is not int or s < 0 for s in steps.values())
                or sum(steps.values()) > duration):
            raise ValueError("invalid serial step timing")
        pair[event] = dict(job=job, started=started, ended=ended, steps=steps,
                           pre_start_s=(started-created).total_seconds(), running_s=duration,
                           total_s=(ended-created).total_seconds(), head=row["head"],
                           checkout=row["checkout"], tree=row["tree"], image=row["image"])

    if not by_change:
        raise ValueError("empty sample")
    if charges is not None:
        if not isinstance(charges, dict) or set(charges) != {str(j) for j in jobs}:
            raise ValueError("need one USD charge per job")
        if any(not isinstance(v, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", v)
               for v in charges.values()):
            raise ValueError("use nonnegative decimal strings for settled charges")
    result = {}
    for pr, pair in sorted(by_change.items()):
        if len(pair) != 2:
            raise ValueError("incomplete pair")
        push, pull = pair["push"], pair["pull_request"]
        if push["head"] != pull["head"] or push["checkout"] != push["head"]:
            raise ValueError("unmatched head or unexpected push checkout")
        if set(push["steps"]) != set(pull["steps"]):
            raise ValueError("different step selection")
        first_end = min(push["ended"], pull["ended"])
        last_start = max(push["started"], pull["started"])
        result[pr] = dict(same_checkout=push["checkout"] == pull["checkout"],
                          same_tree=push["tree"] == pull["tree"],
                          same_image=bool(push["image"]) and push["image"] == pull["image"],
                          overlap_s=max(0, (first_end-last_start).total_seconds()))
        for event, data in pair.items():
            summary = {k: data[k] for k in ("job", "pre_start_s", "running_s", "total_s", "steps")}
            summary["reported_usd"] = charges[str(data["job"])] if charges is not None else None
            result[pr][event] = summary
        if charges is not None:
            result[pr]["pair_usd"] = str(sum(Decimal(charges[str(d["job"])]) for d in pair.values()))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, nargs="?", default=Path(__file__).with_name("pairs.json"))
    parser.add_argument("--charges", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(load(args.file), load(args.charges) if args.charges else None), indent=2))
