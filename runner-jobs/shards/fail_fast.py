"""Model the runner credits to get one fully passing PR with 20 simultaneous shards."""

import argparse
from decimal import Decimal
import json

from check import SHARDS

RATE = Decimal("0.0035")  # credits per minute for floo-2vcpu-ubuntu-2404


def trial(failures, stop_early, runtime=60, lag=5):
    """Each reported failure gets fixed before the next revision. Hidden ones recur."""
    if type(runtime) is not int or runtime <= 0 or type(lag) is not int or lag < 0:
        raise ValueError("need positive runtime and nonnegative cancellation lag in whole seconds")
    if len(failures) > SHARDS or any(type(s) is not int or not 0 < s <= runtime for s in failures):
        raise ValueError("use at most one failure time per shard, within the job duration")
    pending = dict(enumerate(failures))
    rounds = []
    while True:
        cutoff = min(runtime, min(pending.values()) + lag) if pending and stop_early else runtime
        # A result at the cutoff is visible. Other unfinished jobs stop without reports.
        observed = [i for i, t in pending.items() if t <= cutoff]
        charges = [min(pending.get(i, runtime), cutoff) for i in range(SHARDS)]
        cancelled = SHARDS - len(observed) if cutoff < runtime else 0
        rounds.append(dict(failed_shards=observed, cancelled=cancelled,
                           passed=SHARDS - cancelled - len(observed), runner_s=sum(charges)))
        if not pending:
            break
        for i in observed:
            del pending[i]
    total = sum(r["runner_s"] for r in rounds)
    return dict(revisions=len(rounds), runner_s=total,
                credits_per_passing_pr=str(round(total * RATE / 60, 5)), rounds=rounds)


def compare(failures, runtime=60, lag=5):
    return {mode: trial(failures, stop, runtime, lag)
            for mode, stop in (("fail_fast", True), ("finish_all", False))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--failures", nargs="*", type=int, default=[10, 50],
                        help="seconds until failure for each broken shard")
    parser.add_argument("--runtime", type=int, default=60, help="seconds per successful job")
    parser.add_argument("--lag", type=int, default=5, help="seconds to stop after a failure")
    args = parser.parse_args()
    print(json.dumps(compare(args.failures, args.runtime, args.lag), indent=2))
