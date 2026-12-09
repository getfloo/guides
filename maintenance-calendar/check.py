"""Keep recurring slot history separate from individual date overrides."""
from calendar import monthrange
from datetime import date


def monthly(anchor, year, month):
    return date(year, month, min(anchor, monthrange(year, month)[1]))


as_of = date(2026, 3, 29)
slots = {(2026, month): monthly(31, 2026, month) for month in range(1, 5)}
overrides = {(2026, 2): date(2026, 3, 5)}
completed = {(2026, 1)}
outstanding = [(slot, overrides.get(slot, due)) for slot, due in slots.items()
               if slot not in completed and overrides.get(slot, due) < as_of]
assert slots[(2026, 2)] == date(2026, 2, 28)
assert slots[(2026, 3)] == date(2026, 3, 31)
assert slots[(2026, 4)] == date(2026, 4, 30)
assert outstanding == [((2026, 2), date(2026, 3, 5))]
print("February slot moved to March 5 and is overdue; March stays due March 31.")
