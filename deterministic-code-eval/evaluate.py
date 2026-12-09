"""Verify check-in examples with canonical JSON and an expected hash."""
from hashlib import sha256
import json


def solve(values):
    return sorted({number for number in values if number >= 0})


cases = [
    ([-1, 3, 0, 3], [0, 3]),
    ([5, 1, -2, 4, 1], [1, 4, 5]),
    ([], []),
]
expected_hash = "64af4baefdefda1e3a5139890a52a8ba3b87b63af007801513fdda3ceb1d6d86"
encoded = json.dumps([solve(values) for values, _ in cases], separators=(",", ":")).encode()
assert [solve(values) for values, _ in cases] == [answer for _, answer in cases]
assert sha256(encoded).hexdigest() == expected_hash
print(f"Three known-answer cases passed; sha256={expected_hash}.")
