"""Compare four choices for a synthetic private repo. No CI or billing API."""
from decimal import Decimal as D
from math import ceil

# Standard Linux x64 on an existing GitHub Team plan and a dedicated Floo Pro
# subscription. Rates and billing assumptions in README.md. Times are inputs.
def model(required, previews, remaining=3000):
    attempts = required + previews
    minutes = sum(ceil(s / 60) for s in attempts)
    github = max(0, minutes - remaining) * D("0.006")
    credits = sum(attempts) * D("0.21") / 3600
    return minutes, github, credits, max(D(25), credits)


def builds(revisions, requests):
    """Sequential requests in one repo with fixed inputs. Reuse only success."""
    known = set(revisions)
    ready, attempts = set(), []
    for key, seconds, succeeded in requests:
        if key not in known:
            raise ValueError("unknown PR revision")
        if key in ready:
            continue
        attempts.append(seconds)
        if succeeded:
            ready.add(key)
    return attempts


def main():
    # One required 75-second job on every one of five revisions per PR.
    revisions = [(pr, head) for pr in range(400) for head in range(5)]
    checks = [75] * len(revisions)
    requests = [(pr, 4) for pr in range(80)] + [(pr, 4) for pr in range(10)]
    small = builds(revisions, [(key, 120, True) for key in requests])
    every = [120] * len(revisions)
    assert len(small) == 80 and len(checks) == 2000
    assert model(checks, every) == (8000, D("30"), D("22.75"), D("25"))
    assert model(checks, small) == (4160, D("6.96"), D("9.31"), D("25"))
    # When Team minutes are already used, even the on-demand result changes.
    assert model(checks, small, remaining=0)[1] == D("24.96")
    # Charge a failure and its retry. A repeat can reuse success, a new SHA cannot.
    test = builds(revisions, [((0, 3), 15, False), ((0, 3), 120, True),
                              ((0, 3), 120, True), ((0, 4), 120, True)])
    assert test == [15, 120, 120] and model([], test)[0] == 5
    print("policy | checks | previews | GitHub minutes | overage | Floo credits | Pro total")
    for policy, jobs in [("every push", every), ("requested", small)]:
        minutes, gh, credits, pro = model(checks, jobs)
        print(policy, len(checks), len(jobs), minutes, "$" + f"{gh:.2f}", f"{credits:.2f}",
              "$" + f"{pro:.2f}", sep=" | ")


if __name__ == "__main__":
    main()
