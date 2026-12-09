# Replay a deterministic coding evaluation

With Docker running, execute `bash deterministic-code-eval/check.sh` from the repo root. The read-only, network-disabled container runs a checked-in toy task against three known cases. All three pass and the canonical output hash matches. The container is removed on exit. It does not run third-party code or an AI model.
