#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
image=python@sha256:f78d4aeebc7903c6a445e7480e2d765dc0f67e6d235564e66f1f556172e60612
docker run --rm --network none --read-only -v "$PWD:/proof:ro" "$image" python -B /proof/evaluate.py
