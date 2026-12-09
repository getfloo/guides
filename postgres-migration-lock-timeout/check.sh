#!/usr/bin/env bash
set -euo pipefail
db="floo-migration-lock-$$"
scratch="$(mktemp -d)"
trap 'docker rm -fv "$db" >/dev/null 2>&1 || true; rm -rf "$scratch"' EXIT
docker run --rm -d --network none --name "$db" -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine >/dev/null
for _ in {1..30}; do
  if docker exec "$db" pg_isready -q -h 127.0.0.1; then break; fi
  sleep 1
done
docker exec "$db" pg_isready -q -h 127.0.0.1
sql() { docker exec -i "$db" psql -XqAt -v ON_ERROR_STOP=1 -v VERBOSITY=verbose -U postgres "$@"; }
sql -c 'CREATE TABLE records(id INTEGER); INSERT INTO records VALUES (7)'
mkfifo "$scratch/queries"
sql < "$scratch/queries" > "$scratch/session.out" &
session=$!
exec 3>"$scratch/queries"
printf '%s\n' "BEGIN; SELECT * FROM records;" >&3
for _ in {1..50}; do
  if grep -qx 7 "$scratch/session.out"; then break; fi
  sleep .1
done
grep -qx 7 "$scratch/session.out"
if sql -c "SET lock_timeout = '300ms'; ALTER TABLE records ADD COLUMN note text" >"$scratch/ddl.out" 2>&1; then
  echo 'migration unexpectedly passed while lock held' >&2; exit 1
fi
grep -q 55P03 "$scratch/ddl.out"
printf '%s\n' "COMMIT;" >&3
exec 3>&-
wait "$session"
sql -c "SET lock_timeout = '300ms'; ALTER TABLE records ADD COLUMN note text"
test "$(sql -c "SELECT id FROM records")" = 7
echo 'Migration hit lock timeout, then succeeded after the transaction drained; row preserved.'
