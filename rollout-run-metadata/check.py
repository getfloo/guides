"""Build a deterministic synthetic rollout run identity and detect changed inputs."""
from hashlib import sha256
import json


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def record(dataset, image, grader):
    values = {"inputs": sha256(encode(dataset)).hexdigest(),
              "image": image, "grader_revision": grader}
    return {"run_id": sha256(encode(values)).hexdigest(), **values}


dataset = [{"task_id": "demo", "prompt": "synthetic"}]
image = "sha256:" + "a" * 64  # Fixture digest, not a pullable image.
grader = "b" * 40
first = record(dataset, image, grader)
assert first == record([{"prompt": "synthetic", "task_id": "demo"}], image, grader)
assert first["run_id"] != record(dataset, image, "c" * 40)["run_id"]
assert first["run_id"] != record([{"task_id": "other"}], image, grader)["run_id"]
assert first["run_id"] != record(dataset, "sha256:" + "c" * 64, grader)["run_id"]
print("Canonical metadata reproduced its run ID; input, image, and grader changes each changed it.")
