#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
image="floo-browser-checkpoint-fixture:1.58.0"
docker build -q -t "$image" . >/dev/null
docker run --rm --network none --ipc=private -v "$PWD:/proof:ro" "$image" python /proof/check.py
