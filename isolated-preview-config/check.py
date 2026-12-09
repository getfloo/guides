"""Test that a preview uses only a preview-labeled synthetic configuration."""
def select(current_env, candidate):
    if candidate["environment"] != current_env:
        raise ValueError("configuration environment does not match")
    return candidate["value"]


preview = {"environment": "preview", "value": "demo-preview"}
prod = {"environment": "prod", "value": "demo-production"}
assert select("preview", preview) == "demo-preview"
try:
    select("preview", prod)
except ValueError:
    pass
else:
    raise AssertionError("production-labeled value was accepted in preview")
print("Expected preview config loaded; production-labeled synthetic config refused.")
