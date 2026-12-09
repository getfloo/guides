"""Apply assignment-based access to synthetic document metadata."""
from datetime import date

record = {"id": "demo-doc", "kind": "identity-check", "owner": "demo-client",
          "reviewer": "reviewer-1", "expires": date(2026, 8, 2)}


def view(user, now):
    if user != record["reviewer"] or now >= record["expires"]:
        return None
    return {key: record[key] for key in ("id", "kind")}


assert view("reviewer-1", date(2026, 8, 1)) == {"id": "demo-doc", "kind": "identity-check"}
assert view("reviewer-2", date(2026, 8, 1)) is None
assert view("reviewer-1", date(2026, 8, 2)) is None
print("Only the active assigned reviewer saw minimal synthetic metadata before expiry.")
