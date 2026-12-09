"""Check consistency between an admin screen and its write endpoint."""
members = {"op-a": "admin", "op-b": "member"}


def can_manage(identity):
    return members.get(identity) == "admin"


def screen(identity):
    return 200 if can_manage(identity) else 403


writes = []


def api(identity):
    if not can_manage(identity):
        return 403
    writes.append(identity)
    return 204


for who in ("op-b", "unknown"):
    assert screen(who) == api(who) == 403
assert screen("op-a") == 200 and api("op-a") == 204
assert writes == ["op-a"]
print("Shared permission rule denies member and unknown identity; only admin writes.")
