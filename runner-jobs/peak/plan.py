"""Enumerate fixed peak splits. Assumptions are editable, never live measurements."""

from dataclasses import dataclass
from decimal import Decimal as D
from math import ceil

# Paid plans. Standard two-core GitHub-hosted Linux overage and the
# floo-2vcpu-ubuntu-2404 label (8 GiB), checked 2026-12-25.
PLANS = {"Pro": (16, 25, 25), "Team": (64, 250, 250)}
GH_RATE = D("0.006")
FLOO_RATE = D("0.0035")


@dataclass(frozen=True)
class Peak:
    jobs: int = 24
    batches: int = 100
    github_slots: int = 6
    github_seconds: int = 300
    floo_seconds: int = 300
    github_minutes_left: int = 0
    other_vcpus: int = 0
    # Bound by what can actually run together, including matrix throttles.
    placement_slots: int = 24
    floo_initial_wait: int = 0

    def __post_init__(self):
        if any(type(n) is not int or n < 0 for n in vars(self).values()):
            raise ValueError("expected nonnegative whole counts and seconds")
        if not all((self.jobs, self.batches, self.github_seconds, self.floo_seconds)):
            raise ValueError("empty batch or duration")


def finish(count, slots, seconds, initial_wait=0):
    if count == 0:
        return 0
    if slots <= 0:
        return None
    return initial_wait + ceil(count / slots) * seconds


def split(peak, plan, floo_jobs):
    if type(floo_jobs) is not int or not 0 <= floo_jobs <= peak.jobs:
        raise ValueError("invalid split")
    github_jobs = peak.jobs - floo_jobs
    limit, fee, credits = PLANS[plan]
    slots = min(max(0, limit - peak.other_vcpus) // 2, peak.placement_slots)
    left = finish(github_jobs, peak.github_slots, peak.github_seconds)
    right = finish(floo_jobs, slots, peak.floo_seconds, peak.floo_initial_wait)
    if left is None or right is None:
        return None
    minutes = github_jobs * peak.batches * ceil(peak.github_seconds / 60)
    github = max(0, minutes - peak.github_minutes_left) * GH_RATE
    usage = floo_jobs * peak.batches * peak.floo_seconds * FLOO_RATE / 60
    # Buy a new plan only when this split sends work to Floo.
    floo = fee + max(D(0), usage - credits) if floo_jobs else D(0)
    return dict(github_jobs=github_jobs, floo_jobs=floo_jobs, slots=slots,
                seconds=max(left, right), github=github, floo=floo, total=github + floo)


def cheapest(peak, plan, deadline):
    options = (split(peak, plan, n) for n in range(peak.jobs + 1))
    eligible = [row for row in options if row and row["seconds"] <= deadline]
    return min(eligible, key=lambda row: (row["total"], row["seconds"]), default=None)


def show(name, row):
    if row is None:
        print(name, "no feasible split")
        return
    print(f"{name}: GitHub {row['github_jobs']}, Floo {row['floo_jobs']}, "
          f"{row['seconds']}s, ${row['total']:.2f}/month")


if __name__ == "__main__":
    p = Peak()
    show("GitHub only", split(p, "Pro", 0))
    for plan in PLANS:
        show(f"Floo {plan} only", split(p, plan, p.jobs))
    show("Pro within 600s", cheapest(p, "Pro", 600))
    show("Pro limited to six slots", cheapest(Peak(placement_slots=6), "Pro", 600))
    show("Pro limited to five slots", cheapest(Peak(placement_slots=5), "Pro", 600))
    show("Pro with 1s initial wait", cheapest(Peak(floo_initial_wait=1), "Pro", 600))
