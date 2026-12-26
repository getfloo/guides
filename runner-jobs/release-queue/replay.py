"""Model requests arriving while A runs. No GitHub calls or scheduler simulation."""

import json


def arrivals(waiting, queue="single", cancel_in_progress=False):
    if queue not in ("single", "max"):
        raise ValueError("unknown concurrency queue")
    if cancel_in_progress:
        if queue == "max":
            raise ValueError("queue: max conflicts with cancel-in-progress: true")
        raise ValueError("this release example protects the running job")
    pending, cancelled = [], []
    seen = {"A"}
    for request in waiting:
        if request in seen:
            raise ValueError("duplicate request in trace")
        seen.add(request)
        if queue == "single" and pending:
            cancelled.append(pending.pop())
        if len(pending) == 100:
            cancelled.append(request)
        else:
            pending.append(request)
    return dict(running="A", pending=pending, cancelled=cancelled)


def replay():
    overflow = arrivals([f"R{i}" for i in range(1, 102)], "max")
    return dict(single=arrivals(["B", "C"]), maximum=arrivals(["B", "C"], "max"),
                C_waits_before_B=arrivals(["C", "B"], "max"),
                overflow=dict(running=overflow["running"], waiting=len(overflow["pending"]),
                              cancelled=overflow["cancelled"]))


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
