"""Preserve the exception counts known at successive shift handoffs."""
events = [("line-1",2,"open"), ("line-2",6,"open"),
          ("line-1",9,"verified-fixed"), ("line-3",11,"open")]


def remaining(cutoff):
    state = {}
    for key, recorded, result in sorted(events,key=lambda r:r[1]):
        if recorded <= cutoff:
            state[key] = result
    return sorted(key for key,result in state.items() if result == "open")


assert remaining(8) == ["line-1","line-2"]
assert remaining(10) == ["line-2"]
assert remaining(12) == ["line-2","line-3"]
assert remaining(8) == ["line-1","line-2"]
print("Handoff cutoffs retained original open exceptions after later fixes and additions.")
