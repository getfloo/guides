"""Replay four public workflows. Slide only the second push, one second at a time."""
from collections import Counter
from datetime import timedelta

from status import LABELS, RATES, job_seconds, read_jobs, replay, stamp

RUNS = ("51739839318", "51740024260", "51740068409", "51740611916")
SECOND_PUSH = RUNS[2]
VCPUS = {LABELS["test"]: 4, LABELS["pr-check"]: 2}


def sample(rows):
    replay(rows)  # Check run, head, attempt, label and dependent job outcomes.
    windows = []
    credit_seconds = 0
    for job in rows:
        if job["run"] not in RUNS:
            continue
        duration = job_seconds(job)
        if duration is None:
            continue
        label = job["label"]
        credit_seconds += RATES[label] * duration
        windows.append((stamp(job["started"]), stamp(job["finished"]),
                        VCPUS[label], job["run"] == SECOND_PUSH))
    return windows, credit_seconds / 60


def histogram(windows, delay=0):
    """Seconds at each requested CPU count. Jobs occupy [start, finish)."""
    changes = Counter()
    for start, end, cpus, movable in windows:
        offset = timedelta(seconds=delay if movable else 0)
        changes[start + offset] += cpus
        changes[end + offset] -= cpus
    seconds = Counter()
    times = sorted(changes)
    active = 0
    for now, later in zip(times, times[1:]):
        active += changes[now]
        seconds[active] += int((later - now).total_seconds())
    return seconds


def first_fit(windows, limit):
    # A later PR can overlap a delayed push. Check every integer offset
    # through the point where the entire push follows all fixed jobs.
    last = max(end for _, end, _, moving in windows if not moving)
    first = min(start for start, _, _, moving in windows if moving)
    bound = max(0, int((last - first).total_seconds()))
    for delay in range(bound + 1):
        if max(histogram(windows, delay)) <= limit:
            return delay
    return None


if __name__ == "__main__":
    jobs, credits = sample(read_jobs())
    observed = histogram(jobs)
    print(f"{len(jobs)} jobs, peak {max(observed)} requested vCPUs for "
          f"{observed[max(observed)]}s, {credits:.6f} modeled credits")
    for limit in (20, 16, 12, 8):
        over = sum(t for n, t in observed.items() if n > limit)
        delay = first_fit(jobs, limit)
        move = "no fit" if delay is None else f"+{delay}s"
        print(f"{limit} available: {over}s above limit, second push {move}")
