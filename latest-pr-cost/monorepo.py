"""Synthetic private Linux jobs. Whole seconds include setup and cleanup."""
from dataclasses import dataclass
from decimal import Decimal as D


@dataclass(frozen=True)
class Month:
    passes: int
    jobs: int
    minutes: int
    seconds: int

    def bills(self, extra=0):
        """Add 0..60 billed seconds to each started Floo job only."""
        if type(extra) is not int or not 0 <= extra <= 60:
            raise ValueError("Choose whole seconds from 0 through 60")
        github = max(D(0), self.minutes * D("0.006") - 18)
        depot = 200 + max(0, self.seconds - 20000 * 60) * D("0.006") / 60
        usage = (self.seconds + self.jobs * extra) * D("0.0035") / 60
        return github, depot, max(D(25), usage), max(D(250), usage)


def jobs(skip_drafts, retry, cancel):
    # Two draft pushes, ready for review, then the final fix.
    # A separate 3-second result job runs after every attempt, even on skips.
    for duration in (20, 61):
        if not skip_drafts:
            yield duration
        yield 3
    if cancel:  # No suite VM when the ready run never started.
        yield cancel
    yield 3
    if retry:
        yield 120
        yield 3
    yield 300
    yield 3


def month(skip_drafts, cancel=60):
    if type(cancel) is not int or not 0 <= cancel <= 300:
        raise ValueError("Use 0 for never started or 1..300 billed seconds")
    # One final passing head per developer-day, including every twentieth retry.
    heads = 100 * 20
    durations = [s for i in range(1, heads + 1)
                 for s in jobs(skip_drafts, i % 20 == 0, cancel)]
    return Month(heads, len(durations), sum((s + 59) // 60 for s in durations),
                 sum(durations))


if __name__ == "__main__":
    print("policy cancel extra jobs GH_min base_s GitHub Depot Pro Team Pro/pass")
    for skip, cancel, extra in [(False, 60, 0), (True, 0, 0), (True, 60, 0),
                                (True, 61, 0), (True, 60, 60)]:
        m = month(skip, cancel)
        bills = m.bills(extra)
        print("gated" if skip else "all", cancel, extra, m.jobs, m.minutes,
              m.seconds, *(f"{v:.2f}" for v in bills), f"{bills[2]/m.passes:.5f}")
