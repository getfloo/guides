#!/usr/bin/env bash
set -euo pipefail
image=python@sha256:f78d4aeebc7903c6a445e7480e2d765dc0f67e6d235564e66f1f556172e60612
first="$(docker run --rm --network none "$image" python -c 'from pathlib import Path;p=Path("/tmp/task-marker");assert not p.exists();p.write_text("first-task");print(6*7)')"
second="$(docker run --rm --network none "$image" python -c 'from pathlib import Path;assert not Path("/tmp/task-marker").exists();print(3*7)')"
test "$first" = 42
test "$second" = 21
echo 'Two tasks reused one immutable image; second task did not see the first marker.'
