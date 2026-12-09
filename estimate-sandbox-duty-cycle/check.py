"""Compare two synthetic billing windows for the same job timeline."""
events = [(0, 10), (30, 35), (100,105)]
active = sum(end-start for start,end in events)
warm_extension = 30
windows = []
for start,finish in events:
    end = finish + warm_extension
    if windows and start <= windows[-1][1]:
        windows[-1] = (windows[-1][0], max(windows[-1][1],end))
    else:
        windows.append((start,end))
warm = sum(end-start for start,end in windows)
assert active == 20 and windows == [(0,65),(100,135)] and warm == 100
assert events[-1][1] - events[0][0] == 105
print("Same work totals 20 busy seconds, 100 attached seconds, and 105 elapsed through the last command.")
