#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
db="floo-last-item-$$"
scratch=$(mktemp -d)
cleanup() {
  docker rm -fv "$db" >/dev/null 2>&1 || true
  rm -rf "$scratch"
}
trap cleanup EXIT
docker run --rm -d --network none --name "$db" -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine >/dev/null
for _ in {1..30}; do
  if docker exec "$db" pg_isready -q -h 127.0.0.1; then break; fi
  sleep 1
done
docker exec "$db" pg_isready -q -h 127.0.0.1
sql() { docker exec -i "$db" psql -XqAt -v ON_ERROR_STOP=1 -U postgres "$@"; }
sql < setup.sql

# The first checkout keeps its transaction open via a FIFO while the second contests the row.
mkfifo "$scratch/first.sql"
sql -v request_id=first < "$scratch/first.sql" > "$scratch/first.out" &
first=$!
exec 3>"$scratch/first.sql"
printf 'BEGIN;\n' >&3
cat reserve.sql >&3
for _ in {1..50}; do
  if test "$(sql -c "SELECT count(*) FROM pg_stat_activity WHERE state='idle in transaction' AND query LIKE '%INSERT INTO reservations%'")" = 1; then break; fi
  sleep 0.1
done
test "$(sql -c "SELECT count(*) FROM pg_stat_activity WHERE state='idle in transaction' AND query LIKE '%INSERT INTO reservations%'")" = 1
sql -v request_id=second < reserve.sql > "$scratch/second.out" &
second=$!
for _ in {1..50}; do
  if test "$(sql -c "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type='Lock' AND query LIKE '%INSERT INTO reservations%'")" = 1; then break; fi
  sleep 0.1
done
test "$(sql -c "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type='Lock' AND query LIKE '%INSERT INTO reservations%'")" = 1
printf 'COMMIT;\n' >&3
exec 3>&-
wait "$first"
wait "$second"
test "$(cat "$scratch/first.out")" = first
test ! -s "$scratch/second.out"
test "$(sql -c "SELECT count(*) FROM reservations")" = 1
test "$(sql -c "SELECT available FROM inventory WHERE sku='WIDGET'")" = 0
echo "PASS: the second checkout waited; one reservation committed and inventory is zero"
