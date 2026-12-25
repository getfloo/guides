"""Replay one full, two-check workflow per attempt. No provider calls."""
from decimal import Decimal as D

# Freeze both the cohort and expected PR heads before exporting jobs.
HEADS = {17: "c", 18: "d"}
CHECKS = {"unit", "integration"}
# PR, head, full workflow attempt in order for that PR, job, result, seconds
DRAFT = [
    (17, "a", 1, "unit", "success", 12),
    (17, "a", 1, "integration", "success", 44),
    (17, "b", 2, "unit", "cancelled", 8),
    (17, "b", 2, "integration", "never-started", 0),
]
READY = [
    (17, "c", 3, "unit", "success", 12),
    (17, "c", 3, "integration", "success", 44),
    (18, "d", 1, "unit", "success", 12),
    (18, "d", 1, "integration", "failure", 61),
    (18, "d", 2, "unit", "success", 12),
    (18, "d", 2, "integration", "success", 44),
]


def replay(rows):
    attempts = {}
    seconds = minutes = 0
    for pr, head, number, job, result, duration in rows:
        if pr not in HEADS or job not in CHECKS or not head:
            raise ValueError("Unexpected PR, job or empty head")
        if type(number) is not int or number < 1:
            raise ValueError("Use a positive attempt number")
        if result not in {"success", "failure", "cancelled", "never-started"}:
            raise ValueError("Unknown job outcome")
        if (type(duration) is not int or duration < 0
                or (duration == 0) != (result == "never-started")):
            raise ValueError("Use positive whole seconds for started jobs")
        jobs = attempts.setdefault((pr, head, number), {})
        if job in jobs:
            raise ValueError("Duplicate job in attempt")
        jobs[job] = result
        seconds += duration
        minutes += (duration + 59) // 60

    latest = {}
    for (pr, head, number), jobs in attempts.items():
        if jobs.keys() != CHECKS:
            raise ValueError("Incomplete attempt. Record unstarted jobs explicitly.")
        if head == HEADS[pr] and number > latest.get(pr, 0):
            latest[pr] = number
    passed = {pr for pr, n in latest.items()
              if set(attempts[pr, HEADS[pr], n].values()) == {"success"}}
    return passed, minutes, seconds


def report(rows, label):
    passed, minutes, seconds = replay(rows)
    print(label, "green:", sorted(passed), "missing or red:", sorted(HEADS.keys() - passed))
    print(minutes, "GitHub minutes,", seconds, "assumed Floo seconds")
    if not passed:
        print("No passing PRs. Cost per pass undefined.")
        return
    usd = D("0.006") * minutes / len(passed)
    credits = D("0.21") * seconds / 3600 / len(passed)
    print(f"Model per passing PR: GitHub overage ${usd:.3f}, Floo {credits:.7f} credits")


if __name__ == "__main__":
    report(DRAFT + READY, "Each push")
    report(READY, "After draft")
    report(DRAFT + READY[:-2], "Missing retry")
