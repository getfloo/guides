#!/usr/bin/env bash
set -euo pipefail
db="floo-heroku-queue-$$"
scratch="$(mktemp -d)"
trap 'docker rm -fv "$db" >/dev/null 2>&1 || true; rm -rf "$scratch"' EXIT
docker run --rm -d --network none --name "$db" -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine >/dev/null
for _ in {1..30}; do
  if docker exec "$db" pg_isready -q -h 127.0.0.1; then break; fi
  sleep 1
done
docker exec "$db" pg_isready -q -h 127.0.0.1
sql() { docker exec -i "$db" psql -XqAt -v ON_ERROR_STOP=1 -U postgres "$@"; }
sql -c 'CREATE DATABASE source'
sql -c 'CREATE DATABASE target'
sql source <<'SQL'
CREATE TABLE jobs(id text PRIMARY KEY, state text, result int);
INSERT INTO jobs VALUES ('job-1','done',4), ('job-2','queued',NULL);
SQL
docker exec "$db" pg_dump -U postgres --no-owner --no-privileges source >"$scratch/source.sql"
sql target < "$scratch/source.sql"
for _ in 1 2; do
  sql target -c "UPDATE jobs SET state='done',result=8 WHERE id='job-2' AND state='queued'"
done
test "$(sql source -c "SELECT state FROM jobs WHERE id='job-2'")" = queued
test "$(sql target -c 'SELECT id,state,result FROM jobs ORDER BY id')" = $'job-1|done|4\njob-2|done|8'
echo 'Restored pending job ID ran once; previous job and source queue were unchanged.'
