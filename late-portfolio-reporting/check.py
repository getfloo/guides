"""Report overdue portfolio submissions based on facts known at each cutoff."""
from datetime import date

due = {"demo-a": date(2026, 9, 4), "demo-b": date(2026, 9, 4)}
updates = [("demo-a", date(2026, 9, 3), "complete"),
           ("demo-b", date(2026, 9, 7), "complete"),
           ("demo-b", date(2026, 9, 8), "needs_correction"),
           ("demo-b", date(2026, 9, 9), "complete")]


def overdue(as_of):
    states = {}
    for company, seen, status in sorted(updates, key=lambda item: item[1]):
        if seen <= as_of:
            states[company] = status
    return sorted(company for company, deadline in due.items()
                  if deadline < as_of and states.get(company) != "complete")


assert overdue(date(2026, 9, 5)) == ["demo-b"]
assert overdue(date(2026, 9, 7)) == []
assert overdue(date(2026, 9, 8)) == ["demo-b"]
assert overdue(date(2026, 9, 9)) == []
print("Point-in-time overdue counts: 1, 0, 1, 0; later corrections do not rewrite prior views.")
