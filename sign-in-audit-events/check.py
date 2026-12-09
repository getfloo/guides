"""Project synthetic auth activity to fixed, credential-free dashboard fields."""
from collections import Counter


def build_event(raw):
    code = {"accepted": "sign_in_ok", "denied": "sign_in_denied"}[raw["decision"]]
    return {"id": raw["event_id"], "kind": code, "app": raw["app"],
            "timestamp": raw["timestamp"]}


envelope = {"app": "portal-demo", "timestamp": "2026-07-02T15:00:00Z",
            "cookie": "synthetic-cookie", "password": "synthetic-password"}
events = [
    build_event({**envelope, "event_id": f"event-{i}", "decision": decision})
    for i, decision in enumerate(("accepted", "denied", "denied"))
]
assert Counter(event["kind"] for event in events) == {"sign_in_ok": 1, "sign_in_denied": 2}
assert all(set(event) == {"id", "kind", "app", "timestamp"} for event in events)
assert not any("synthetic-" in repr(event) for event in events)
print("One accepted and two denied sign-ins; no raw credentials or cookies retained.")
