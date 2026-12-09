"""Verify a synthetic reporting credential can list data but cannot modify it."""
from hashlib import sha256

keys = {sha256(b"demo-reporting-read").hexdigest(): {"reports:read"}}
rows = {"daily": 42}


def operation(secret, method):
    scope = {"GET": "reports:read", "POST": "reports:write"}[method]
    if scope not in keys.get(sha256(secret).hexdigest(), set()):
        return 403, None
    if method == "POST":
        rows["daily"] = 0
    return 200, rows["daily"]


assert operation(b"demo-reporting-read", "GET") == (200, 42)
assert operation(b"demo-reporting-read", "POST") == (403, None)
assert operation(b"unknown", "GET") == (403, None)
assert rows["daily"] == 42
print("Reporting key read one row; write and unknown credential denied.")
