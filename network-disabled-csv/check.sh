#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
image=python@sha256:f78d4aeebc7903c6a445e7480e2d765dc0f67e6d235564e66f1f556172e60612
net="csv-demo-network-$$"
canary="csv-demo-canary-$$"
trap 'docker rm -f "$canary" >/dev/null 2>&1 || true; docker network rm "$net" >/dev/null 2>&1 || true' EXIT
docker network create --internal "$net" >/dev/null
docker run --rm -d --name "$canary" --network "$net" "$image" python -m http.server 8080 >/dev/null
for _ in {1..30}; do
  if docker exec "$canary" python -c 'import socket; socket.create_connection(("127.0.0.1",8080), .25).close()' >/dev/null 2>&1; then break; fi
  sleep .1
done
ip=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$canary")
test -n "$ip"
docker run --rm --network "$net" --read-only -v "$PWD:/proof:ro" "$image" python -B /proof/check.py "$ip" reachable
docker run --rm --network none --read-only -v "$PWD:/proof:ro" "$image" python -B /proof/check.py "$ip" unreachable
