"""Compare two runners under the same assumed distribution of cache restores."""
import argparse
import csv
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path

from compare import compare


def scenario(rows, exact=50, partial=None):
    if any(type(p) is not int or not 0 <= p <= 100
           for p in (exact, partial) if p is not None) or exact is None:
        raise ValueError("use whole percentages from 0 to 100")
    results = compare(rows)
    if any("unknown" in r["by_restore"] for r in results.values()):
        raise ValueError("resolve unknown restore states first")
    if partial is None and any("partial" in r["by_restore"] for r in results.values()):
        raise ValueError("set --partial explicitly when partial restores occur")
    partial = partial or 0
    if exact + partial > 100:
        raise ValueError("exact and partial percentages exceed 100")
    weights = {"exact": exact, "partial": partial, "miss": 100 - exact - partial}
    output = {}
    for runner, observed in results.items():
        charge = passes = runtime = elapsed = Decimal(0)
        for state, percent in weights.items():
            if not percent:
                continue
            group = observed["by_restore"].get(state)
            if not group:
                raise ValueError(f"{runner} has no {state} attempts for this scenario")
            weight = Decimal(percent) / 100
            charge += weight * group["charged_usd"] / group["attempts"]
            passes += weight * group["passes"] / group["attempts"]
            runtime += weight * group["mean_run_s"]
            elapsed += weight * group["mean_queue_plus_run_s"]
        # Include costs even when a restore state produced zero passes.
        output[runner] = {
            "sample_attempts": {s: g["attempts"] for s, g in observed["by_restore"].items()},
            "observed_usd_per_pass": observed["cost_per_pass_usd"],
            "modeled_usd_per_attempt": charge,
            "modeled_pass_rate": passes,
            "modeled_usd_per_pass": charge / passes if passes else None,
            "modeled_run_s_per_attempt": runtime,
            "modeled_queue_plus_run_s_per_attempt": elapsed,
        }
    return {"attempt_mix_pct": weights, "runners": output}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, default=Path(__file__).with_name("sample.csv"))
    parser.add_argument("--exact", type=int, default=50, help="exact hits as a percent of attempts")
    parser.add_argument("--partial", type=int, help="partial matches as a percent of attempts")
    opts = parser.parse_args()
    try:
        with opts.csv.open(encoding="utf-8", newline="") as fp:
            report = scenario(csv.DictReader(fp), opts.exact, opts.partial)
    except (OSError, KeyError, AttributeError, InvalidOperation, ValueError, csv.Error) as exc:
        parser.error(f"check the input and percentages ({exc})")
    print(json.dumps(report, indent=2, default=str))
