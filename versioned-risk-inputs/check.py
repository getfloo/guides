"""Record synthetic model input versions and replay a deterministic score."""
from hashlib import sha256
import json


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def run(data, rules):
    manifest = {"input_digest": digest(data), "rule_digest": digest(rules), "unit": "synthetic_points"}
    return digest(manifest), sum(data[key] * weight for key, weight in rules.items())


original = {"delays": 2, "checks": 4}
weights = {"delays": 3, "checks": 2}
run_id, result = run(original, weights)
assert result == 14
assert run({"checks": 4, "delays": 2}, weights) == (run_id, 14)
amended_run, amended_score = run(original, {**weights, "delays": 4})
assert amended_run != run_id and amended_score == 16
assert run(original, weights) == (run_id, 14)
print("Original score replayed as 14; changing the rule produced a new run and score 16.")
