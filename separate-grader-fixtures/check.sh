#!/usr/bin/env bash
set -euo pipefail
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
mkdir "$scratch/agent-input" "$scratch/private-grader"
printf '4\n' >"$scratch/agent-input/task.txt"
printf '8\n' >"$scratch/private-grader/expected.txt"
image=python@sha256:f78d4aeebc7903c6a445e7480e2d765dc0f67e6d235564e66f1f556172e60612
computed="$(docker run --rm --network none --read-only -v "$scratch/agent-input:/work:ro" "$image" python -c 'from pathlib import Path;p=Path("/work");assert sorted(x.name for x in p.iterdir())==["task.txt"];print(int((p/"task.txt").read_text())*2)')"
expected="$(cat "$scratch/private-grader/expected.txt")"
test "$expected" = "$computed"
echo 'Task container received only the task file; separate grader verified its output.'
