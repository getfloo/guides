"""Keep public checks free and use the same private workload for every route."""

import argparse
from decimal import Decimal as D

from plan import GH_RATE, Peak, split


def monthly(private, public=30, allowance=D("18")):
    if not allowance.is_finite() or min(private, public, allowance) < 0:
        raise ValueError("negative count or invalid allowance")
    # Consume only whole ten-minute jobs before switching providers.
    # Apply any partial remaining allowance to the GitHub bill too.
    minutes = int(allowance // GH_RATE)
    first = min(private, minutes // 10)
    p = Peak(jobs=private, batches=1, github_seconds=600, floo_seconds=600,
             github_minutes_left=minutes) if private else None

    def cost(github_jobs):
        gh = max(D(0), github_jobs * 10 * GH_RATE - allowance)
        floo = split(p, "Pro", private - github_jobs)["floo"] if p else D(0)
        return gh + floo

    return dict(public=public, private=private, github=cost(private),
                split=cost(first), overflow=private - first, all_private_floo=cost(0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--public", type=int, default=30)
    parser.add_argument("--private", type=int, nargs="+", default=[300, 716, 717, 720, 721])
    parser.add_argument("--remaining-usd", type=D, default=D("18"))
    opts = parser.parse_args()
    for jobs in opts.private:
        row = monthly(jobs, opts.public, opts.remaining_usd)
        print("public={public} private={private} GitHub=${github:.4f} "
              "split=${split:.4f} ({overflow} on Floo) "
              "all_private_on_Floo=${all_private_floo:.4f}".format(**row))
