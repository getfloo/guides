#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
db="floo-booking-range-$$"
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
sql() { docker exec -i "$db" psql -XqAt -v ON_ERROR_STOP=1 -v VERBOSITY=verbose -U postgres "$@"; }
sql < setup.sql

# Keep the first transaction open until the second backend is waiting on its lock.
mkfifo "$scratch/first.sql"
sql < "$scratch/first.sql" > "$scratch/first.out" &
first=$!
exec 3>"$scratch/first.sql"
cat >&3 <<'SQL'
BEGIN;
INSERT INTO bookings VALUES ('first', 'room-a', '2026-12-10 09:00Z', '2026-12-10 10:00Z');
SQL
await_backend() {
  local predicate=$1
  for _ in {1..60}; do
    if test "$(sql -c "SELECT count(*) FROM pg_stat_activity WHERE pid <> pg_backend_pid() AND query LIKE 'INSERT INTO bookings%' AND ($predicate)")" = 1; then return; fi
    sleep 0.1
  done
  echo "Could not observe expected backend state: $predicate" >&2
  exit 1
}
await_backend "state = 'idle in transaction'"
sql -c "INSERT INTO bookings VALUES ('overlap', 'room-a', '2026-12-10 09:30Z', '2026-12-10 10:30Z');" > "$scratch/second.out" 2>&1 &
second=$!
await_backend "wait_event_type = 'Lock'"
printf 'COMMIT;\n' >&3
exec 3>&-
wait "$first"
if wait "$second"; then
  echo 'Expected the second booking to be rejected' >&2
  exit 1
fi
grep -q '23P01' "$scratch/second.out"
test "$(sql -c 'SELECT booking_id FROM bookings')" = first

sql <<'SQL'
INSERT INTO bookings VALUES ('adjacent', 'room-a', '2026-12-10 10:00Z', '2026-12-10 11:00Z');
INSERT INTO bookings VALUES ('other-room', 'room-b', '2026-12-10 09:30Z', '2026-12-10 10:30Z');
SQL
test "$(sql -c 'SELECT booking_id FROM bookings ORDER BY booking_id')" = $'adjacent\nfirst\nother-room'
echo 'PASS: overlapping request waited, then failed with SQLSTATE 23P01'
echo 'PASS: adjacent times and overlapping times in another room were accepted'
