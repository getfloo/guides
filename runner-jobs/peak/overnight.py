"""Incremental compute cost for a private overnight suite, one billing period."""
import argparse
from decimal import Decimal as D
from fractions import Fraction as F
from math import ceil

from plan import FLOO_RATE, GH_RATE, PLANS


def compare(attempts=30, github_seconds=121, floo_seconds=121,
            github_usd=D("0.18"), unused_pro_credits=D(0)):
    """Use equal-duration attempts per host. Leave public standard jobs on GitHub."""
    if type(attempts) is not int or attempts <= 0:
        raise ValueError("attempts must be a positive integer")
    for seconds in (github_seconds, floo_seconds):
        if type(seconds) is not int or not 1 <= seconds <= 21600:
            raise ValueError("each duration must be 1 through 21600 whole seconds")
    _, fee, included = PLANS["Pro"]
    if not all(isinstance(v, D) and v.is_finite() and v >= 0
               for v in (github_usd, unused_pro_credits)) or unused_pro_credits > included:
        raise ValueError("use a nonnegative allowance and 0 through 25 unused Pro credits")
    minutes = attempts * ((github_seconds + 59) // 60)
    github = max(F(0), minutes * F(GH_RATE) - F(github_usd))
    per_second = attempts * F(FLOO_RATE) / 60
    usage = floo_seconds * per_second
    existing = max(F(0), usage - F(unused_pro_credits))
    new = fee + max(F(0), usage - included)
    # A tie does not qualify. Compute the boundary before rounding dollars for display.
    limit = ceil((github + F(unused_pro_credits)) / per_second) - 1 if github else 0
    return minutes, github, usage, existing, new, max(0, min(limit, 21600))


def display(amount):
    return f"{D(amount.numerator) / D(amount.denominator):.5f}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempts", type=int, default=30)
    parser.add_argument("--github-seconds", type=int, default=121)
    parser.add_argument("--floo-seconds", type=int, default=121)
    parser.add_argument("--github-usd", type=D, default=D("0.18"),
                        help="remaining included GitHub compute for these jobs")
    parser.add_argument("--unused-pro-credits", type=D, default=D(0),
                        help="monthly credits on an existing plan that would expire unused")
    try:
        minutes, github, usage, existing, new, limit = compare(**vars(parser.parse_args()))
    except ValueError as error:
        parser.error(str(error))
    print(f"GitHub: {minutes} private minutes, ${display(github)} extra")
    print(f"Floo: {display(usage)} credits")
    print(f"Existing Pro: ${display(existing)} extra usage value")
    print(f"New Pro: ${display(new)} including plan")
    print(f"Existing Pro costs less through {limit} seconds per attempt" if limit
          else "Existing Pro cannot cost less for a whole-second attempt")
