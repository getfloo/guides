#!/usr/bin/env bash
set -euo pipefail
db="floo-read-role-$$"
scratch=$(mktemp -d)
trap 'docker rm -fv "$db" >/dev/null 2>&1 || true; rm -rf "$scratch"' EXIT
docker run --rm -d --network none --name "$db" -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine >/dev/null
for _ in {1..30}; do
  if docker exec "$db" pg_isready -q -h 127.0.0.1; then break; fi
  sleep 1
done
docker exec "$db" pg_isready -q -h 127.0.0.1
sql() { docker exec -i "$db" psql -d postgres -XqAt -v ON_ERROR_STOP=1 -v VERBOSITY=verbose "$@"; }
sql -U postgres <<'SQL'
CREATE ROLE report_reader LOGIN;
CREATE SCHEMA reporting;
CREATE SCHEMA private;
CREATE TABLE reporting.daily_total (total integer);
CREATE TABLE private.contacts (label text);
INSERT INTO reporting.daily_total VALUES (9);
INSERT INTO private.contacts VALUES ('synthetic');
GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON reporting.daily_total TO report_reader;
SQL
test "$(sql -U report_reader -c 'SELECT total FROM reporting.daily_total')" = 9
for q in "UPDATE reporting.daily_total SET total = 0" "SELECT label FROM private.contacts"; do
  if sql -U report_reader -c "$q" >"$scratch/result" 2>&1; then
    echo 'Unexpected permission' >&2; exit 1
  fi
  grep -q '42501' "$scratch/result"
done
test "$(sql -U postgres -c 'SELECT total FROM reporting.daily_total')" = 9
echo 'Reporting SELECT passed; write and unrelated schema read denied with 42501.'
