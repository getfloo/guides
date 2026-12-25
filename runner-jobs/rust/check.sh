#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export CARGO_TARGET_DIR="$work/target"
export CARGO_HOME="$work/cargo"
rustc -vV
cargo --version
for state in clean reused; do
  cargo build --release --frozen --jobs 4 --message-format=json > "$work/build.jsonl"
  python3 - "$state" "$work/build.jsonl" <<'PY'
import json
import sys

state, filename = sys.argv[1:]
with open(filename) as source:
    events = [json.loads(line) for line in source]
fresh = [e["fresh"] for e in events if e["reason"] == "compiler-artifact"
         and e["target"]["name"] == "runner-budget"]
if fresh != [state == "reused"]:
    raise SystemExit(f"unexpected {state} artifact flags: {fresh}")
print(state, "fresh =", fresh[0])
PY
  "$CARGO_TARGET_DIR/release/runner-budget" > "$work/$state"
done
cmp "$work/clean" "$work/reused"
cat "$work/clean"
cargo test --release --frozen --jobs 4
