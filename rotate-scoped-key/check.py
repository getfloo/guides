"""Test overlapping synthetic read credentials before retiring the old one."""
from hashlib import sha256

keys = {}


def add(alias, value):
    keys[sha256(value.encode()).hexdigest()] = (alias, "read")


def allowed(value, scope):
    record = keys.get(sha256(value.encode()).hexdigest())
    return record is not None and record[1] == scope


old, new = "demo-old-key", "demo-new-key"
add("old", old)
assert allowed(old, "read") and not allowed(old, "write")
add("new", new)
assert allowed(old, "read") and allowed(new, "read")
del keys[sha256(old.encode()).hexdigest()]
assert not allowed(old, "read") and allowed(new, "read") and not allowed(new, "write")
print("Same read scope during overlap; new key works after old key is retired.")
