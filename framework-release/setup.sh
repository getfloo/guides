#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

case "${1:-both}" in
  both|laravel|nuxt) mode=${1:-both} ;;
  *) echo 'Usage: bash setup.sh [both|laravel|nuxt]' >&2; exit 2 ;;
esac
case "${NODE_MAJOR:-24}" in
  24) node=node:24-alpine@sha256:80f2cfe3778a08189de747e5b7d670968dd9e601092b58715685a91683d8ed70 ;;
  22) node=node:22-slim@sha256:5ec23b7c622b00547753bc6ffd78085dd868a68aeb41c8e0a1418f033e13d96d ;;
  *) echo 'Choose NODE_MAJOR=22 or 24' >&2; exit 2 ;;
esac
case "${PG_MAJOR:-19}" in
  19) pg=postgres:19.0-alpine@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8
      pgdata=/var/lib/postgresql ;;
  17) pg=postgres@sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73
      pgdata=/var/lib/postgresql/data ;;
  *) echo 'Choose PG_MAJOR=17 or 19' >&2; exit 2 ;;
esac
prefix="floo-replay-$(date +%s)-$$-$RANDOM"
socket=$(docker volume create)
cleanup() {
  docker rm -fv "$prefix" >/dev/null 2>&1 || true
  docker volume rm "$socket" >/dev/null || echo "Could not remove test socket volume $socket" >&2
  for stage in php server script runner complete; do
    docker image rm "$prefix:$stage" >/dev/null 2>&1 || true
  done
}
trap cleanup EXIT
trap 'exit 130' INT TERM
if ! docker image inspect "$pg" >/dev/null 2>&1; then docker pull "$pg" >&2; fi
if [ "$mode" != nuxt ]; then
  docker build --load --quiet -t "$prefix:php" queue >&2
fi
if [ "$mode" != laravel ]; then
  for stage in server script runner complete; do
    docker build --load --quiet --target "$stage" --build-arg "NODE_IMAGE=$node" -t "$prefix:$stage" nuxt >&2
  done
fi

docker run -d --pull never --network none --name "$prefix" --tmpfs "$pgdata" \
  -v "$socket:/var/run/postgresql" -e POSTGRES_HOST_AUTH_METHOD=trust "$pg" -c 'listen_addresses=' >/dev/null
ready=false
for _ in {1..100}; do
  if docker exec "$prefix" sh -c 'test "$(cat /proc/1/comm)" = postgres && pg_isready -U postgres' >/dev/null 2>&1; then
    ready=true; break
  fi
  sleep .25
done
if [ "$ready" != true ]; then echo 'Postgres startup timed out' >&2; exit 1; fi
for db in producer other release; do docker exec "$prefix" createdb -U postgres "$db"; done
docker exec "$prefix" psql -U postgres -At -c 'show server_version'
run=(docker run --rm --network none --pull never)
if [ "$mode" != nuxt ]; then
  "${run[@]}" -v "$socket:/s" "$prefix:php" env -i PATH=/usr/local/bin:/usr/bin:/bin sh check.sh
fi
if [ "$mode" = laravel ]; then exit 0; fi

for stage in server script runner complete; do
  image=$(docker image inspect "$prefix:$stage" --format '{{.Id}}')
  if [ "$stage" = server ]; then "${run[@]}" "$image" node --version; fi
  echo "$stage $image"
  "${run[@]}" -i "$image" node --input-type=module < nuxt/http.mjs
  migrate() { "${run[@]}" -v "$socket:/s" "$image" node migrate.mjs; }
  case "$stage" in
    server) expected="Cannot find module '/app/migrate.mjs'" ;;
    script) expected="Cannot find package 'postgres'" ;;
    runner) expected="ENOENT: no such file or directory, open '/app/migrations/001.sql'" ;;
    complete) migrate; migrate; continue ;;
  esac
  if out=$(migrate 2>&1); then echo 'Expected migration failure' >&2; exit 1; fi
  if [[ "$out" != *"$expected"* ]]; then echo "$out" >&2; exit 1; fi
  echo "Expected failure: $expected"
  table=$(docker exec "$prefix" psql -At -U postgres -d release -c "select to_regclass('public.preview_receipts') is null")
  test "$table" = t
done
