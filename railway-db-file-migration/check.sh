#!/usr/bin/env bash
set -euo pipefail
db="floo-railway-export-$$"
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
sql -c 'CREATE DATABASE destination'
sql source <<'SQL'
CREATE TABLE uploads (id int, name text);
INSERT INTO uploads VALUES (1, 'example.txt');
SQL
docker exec "$db" pg_dump -U postgres --no-owner --no-privileges source > "$scratch/db.sql"
sql destination < "$scratch/db.sql"
for name in source destination; do
  sql "$name" -c "COPY (SELECT id,name FROM uploads ORDER BY id) TO STDOUT WITH CSV" > "$scratch/$name.rows"
done
cmp "$scratch/source.rows" "$scratch/destination.rows"
mkdir "$scratch/files" "$scratch/restored"
printf '%s\n' 'synthetic uploaded content' > "$scratch/files/example.txt"
tar -C "$scratch/files" -cf "$scratch/files.tar" .
tar -C "$scratch/restored" -xf "$scratch/files.tar"
source_hash=$(shasum -a 256 "$scratch/files/example.txt" | cut -d ' ' -f1)
restored_hash=$(shasum -a 256 "$scratch/restored/example.txt" | cut -d ' ' -f1)
test "$source_hash" = "$restored_hash"
echo 'Ordered Postgres rows matched; restored file SHA-256 matched.'
