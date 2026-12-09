"""Check an application return route against an exact list of public origins."""
from urllib.parse import urlsplit

CALLBACKS = {
    "https://portal.example.test": "https://portal.example.test/auth/callback",
    "https://portal-dev.example.test": "https://portal-dev.example.test/auth/callback",
}


def callback_for(origin):
    if origin not in CALLBACKS:
        raise ValueError("unknown app origin")
    return CALLBACKS[origin]


for origin in CALLBACKS:
    callback = callback_for(origin)
    assert callback == origin + "/auth/callback"
    assert urlsplit(callback).scheme == "https"
assert callback_for("https://portal.example.test") != callback_for("https://portal-dev.example.test")

try:
    callback_for("https://unregistered.example.test")
except ValueError as exc:
    assert str(exc) == "unknown app origin"
else:
    raise AssertionError("an unknown app origin produced a callback")
print("Both environments resolved to separate exact HTTPS callbacks; unknown origin rejected.")
