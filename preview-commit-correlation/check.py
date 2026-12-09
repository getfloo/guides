"""Do not let a superseded SHA's preview update replace the branch head status."""
events = [
    {"branch":"feature", "head":"sha-new", "kind":"head"},
    {"branch":"feature", "head":"sha-old", "kind":"ready"},
    {"branch":"feature", "head":"sha-new", "kind":"queued"},
    {"branch":"feature", "head":"sha-old", "kind":"failed"},
    {"branch":"feature", "head":"sha-new", "kind":"ready"},
]
head, statuses, timeline = {}, {}, []
for event in events:
    branch, sha, kind = (event[key] for key in ("branch","head","kind"))
    if kind == "head":
        head[branch] = sha
        continue
    statuses[branch, sha] = kind
    timeline.append(statuses.get((branch,head[branch]),"no-event-for-head"))
assert timeline == ["no-event-for-head","queued","queued","ready"]
print("Old ready and failed replies did not replace queued or ready status for branch head.")
