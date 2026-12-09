#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")" && pwd)
name="floo-port-demo-$$"
cleanup() {
  docker rm -f "$name-app" >/dev/null 2>&1 || true
  docker network rm "$name" >/dev/null 2>&1 || true
  docker image rm "$name" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker build --quiet -t "$name" "$root" >/dev/null
docker network create --internal "$name" >/dev/null

run_case() {
  local label=$1 expected=$2
  shift 2
  docker run --detach --name "$name-app" --network "$name" --network-alias app -e PORT=8080 "$@" "$name" >/dev/null
  for i in {1..30}; do
    if docker logs "$name-app" 2>&1 | grep -q 'listening on'; then break; fi
    sleep 1
  done
  docker logs "$name-app" 2>&1 | grep -q 'listening on'
  docker run --rm --network "$name" --entrypoint python "$name" -c '
import sys
from urllib.error import URLError
from urllib.request import urlopen
try:
    with urlopen("http://app:8080/", timeout=3) as res:
        assert res.status == 200 and res.read() == b"ready\n"
except URLError:
    actual = "unreachable"
else:
    actual = "200"
assert actual == sys.argv[1], (sys.argv[1], actual)
print(f"{sys.argv[2]}: {actual}")
' "$expected" "$label"
  docker rm -f "$name-app" >/dev/null
}

run_case 'Hard-coded port' unreachable -e FIXED_PORT=3000
run_case 'Loopback bind' unreachable -e BIND=127.0.0.1
run_case 'Configured port and all interfaces' 200
