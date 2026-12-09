"""Replay a retained artifact without rerunning its producer."""
from hashlib import sha256
import json
import random

artifact = b'{"answer": "42"}'
before = sha256(artifact).hexdigest()


def grade(body, seed):
    expected = json.loads(body)["answer"] == "42"
    return expected and random.Random(seed).random() < 0.5


assert grade(artifact, 1) != grade(artifact, 2)
assert grade(artifact, 1) == grade(artifact, 1)
assert sha256(artifact).hexdigest() == before
print("Identical artifact gives different grades under varied seeds; fixed seed repeats.")
