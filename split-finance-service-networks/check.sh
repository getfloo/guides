#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
image=python@sha256:f78d4aeebc7903c6a445e7480e2d765dc0f67e6d235564e66f1f556172e60612
public_net="floo-report-public-$$"
private_net="floo-report-private-$$"
public_api="floo-report-summary-$$"
private_api="floo-report-detail-$$"
cleanup() {
  docker rm -f "$public_api" "$private_api" >/dev/null 2>&1 || true
  docker network rm "$public_net" "$private_net" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker network create --internal "$public_net" >/dev/null
docker network create --internal "$private_net" >/dev/null
docker run --rm -d --name "$public_api" --network "$public_net" -e BODY=public-summary -v "$PWD:/proof:ro" "$image" python -B /proof/service.py >/dev/null
docker run --rm -d --name "$private_api" --network "$private_net" -e BODY=private-details -v "$PWD:/proof:ro" "$image" python -B /proof/service.py >/dev/null
for api in "$public_api" "$private_api"; do
  for _ in {1..30}; do
    if docker exec "$api" python -c 'import socket;socket.create_connection(("127.0.0.1",8080),.25).close()' >/dev/null 2>&1; then break; fi
    sleep .1
  done
done
detail_ip=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$private_api")
docker run --rm --network "$private_net" -v "$PWD:/proof:ro" "$image" python -B /proof/probe.py "$detail_ip" private-details
docker run --rm --network "$public_net" -v "$PWD:/proof:ro" "$image" python -B /proof/probe.py "$public_api" public-summary
docker run --rm --network "$public_net" -v "$PWD:/proof:ro" "$image" python -B /proof/probe.py "$detail_ip" unreachable
