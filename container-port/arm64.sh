#!/usr/bin/env bash
# Build one ARM-only library twice and test what the running Python process loaded.
set -euo pipefail
image=python@sha256:1881c05f01b230414fa4b1fc23f0ac4890a34d1ebdfddbf8e06324dc0bf02ff3
docker run --rm -i --network none --platform linux/arm64 --user 65534:65534 \
  --read-only --tmpfs /work:exec,size=32m,mode=1777 -w /work -e TMPDIR=/work \
  "$image" sh -eu <<'CONTAINER'
mkdir intended stale
cat > score.c <<'C'
#ifndef __aarch64__
#error This example requires an ARM64 compiler
#endif
int score(int units) { return units * FACTOR; }
C
gcc -shared -fPIC -DFACTOR=2 score.c -o intended/libscore.so
gcc -shared -fPIC -DFACTOR=3 score.c -o stale/libscore.so
cat > check.py <<'PY'
from ctypes import CDLL
from pathlib import Path


def machine(path):
    with open(path, "rb") as f:
        header = f.read(20)
    if header[:6] != bytes.fromhex("7f454c460201"):
        raise ValueError("expected 64-bit little-endian ELF")
    return int.from_bytes(header[18:20], "little")


lib = CDLL("libscore.so")
result = lib.score(21)
paths = {line.split(maxsplit=5)[5] for line in Path("/proc/self/maps").read_text().splitlines()
         if line.endswith("/libscore.so")}
if len(paths) != 1:
    raise SystemExit("expected exactly one loaded score library")
loaded = paths.pop()
if machine("/proc/self/exe") != 183 or machine(loaded) != 183:
    raise SystemExit("expected AArch64 for process and library")
if not Path(loaded).samefile("intended/libscore.so") or result != 42:
    raise SystemExit(f"rejected {loaded}, score={result}")
print(f"AArch64 process and library, {loaded}, score={result}")
PY
if LD_LIBRARY_PATH=/work/stale:/work/intended python -B check.py 2>error; then
  echo "unexpected acceptance of stale library" >&2
  exit 1
fi
grep -Fx 'rejected /work/stale/libscore.so, score=63' error
LD_LIBRARY_PATH=/work/intended python -B check.py
CONTAINER
