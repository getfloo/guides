"""Size one nightly matrix beside one release check. No capacity is reserved."""

from plan import PLANS, finish


def width(plan, *, other, available, release, nightly=2, jobs=12, seconds=300):
    """available counts simultaneous placements for this mix, after unrelated work."""
    if plan not in PLANS:
        raise ValueError("choose a paid Pro or Team plan")
    if any(type(n) is not int or n < 0 for n in (other, available, release, nightly, jobs, seconds)):
        raise ValueError("use nonnegative whole numbers")
    if release not in (0, 2, 4) or nightly not in (2, 4) or not jobs or not seconds:
        raise ValueError("check label sizes, job count and duration")
    free = PLANS[plan][0] - other
    if release and (available == 0 or free < release):
        raise ValueError("release cannot fit even with nightly paused")
    by_cpu = max(0, free - release) // nightly
    by_placement = available - int(release > 0)
    slots = min(jobs, by_cpu, by_placement)
    return slots, finish(jobs, slots, seconds)


if __name__ == "__main__":
    print("plan / available placements / release vCPUs / nightly width / ideal seconds")
    for plan, available, release in (("Pro", 7, 0), ("Pro", 7, 4), ("Pro", 4, 4), ("Team", 4, 4)):
        print(plan, available, release, *width(plan, other=4, available=available, release=release))
