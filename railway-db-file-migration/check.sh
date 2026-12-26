#!/usr/bin/env bash
set -euo pipefail
scratch="$(mktemp -d)"
db=""
cleanup() {
  if [[ -n "$db" ]]; then docker rm -fv "$db" >/dev/null; fi
  rm -rf "$scratch"
}
trap cleanup EXIT
image=postgres:17-alpine@sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73
db=$(docker run --rm -d --network none -e POSTGRES_HOST_AUTH_METHOD=trust "$image")
for _ in {1..60}; do
  if docker exec "$db" pg_isready -q -h 127.0.0.1 -U postgres; then break; fi
  sleep 1
done
docker exec "$db" pg_isready -q -h 127.0.0.1 -U postgres
sql() { docker exec -i "$db" psql -XqAt -v ON_ERROR_STOP=1 -U postgres "$@"; }
sql -c 'CREATE DATABASE source'
sql -c 'CREATE DATABASE destination'
sql source <<'SQL'
CREATE TABLE uploads (id int PRIMARY KEY, name text UNIQUE NOT NULL, digest text NOT NULL);
INSERT INTO uploads VALUES
  (1, 'ticket.txt', encode(sha256('ticket-v2'::bytea),'hex')),
  (2, 'label.txt', encode(sha256('label-v1'::bytea),'hex'));
SQL
mkdir "$scratch/files" "$scratch/restored"
printf %s ticket-v2 > "$scratch/files/ticket.txt"
printf %s label-v1 > "$scratch/files/label.txt"
tar -C "$scratch/files" -cf "$scratch/files.tar" .
docker exec "$db" pg_dump -U postgres --no-owner --no-privileges source > "$scratch/db.sql"
sql destination < "$scratch/db.sql"
for name in source destination; do
  sql "$name" -c 'SELECT id,name,digest FROM uploads ORDER BY id' > "$scratch/$name.rows"
done
cmp "$scratch/source.rows" "$scratch/destination.rows"
test "$(wc -l < "$scratch/destination.rows")" -eq 2

# These are fixed synthetic keys, not paths supplied by users.
verify() {
  local id name expected actual
  while IFS='|' read -r id name expected; do
    if [[ ! -f "$scratch/restored/$name" ]]; then echo "missing $id"; return; fi
    actual=$(shasum -a 256 "$scratch/restored/$name" | cut -d ' ' -f1)
    if [[ "$actual" != "$expected" ]]; then echo "mismatch $id"; return; fi
  done < "$scratch/destination.rows"
  echo "verified"
}

# Same rows and names. A stale file can even have the right byte count.
printf %s ticket-v1 > "$scratch/restored/ticket.txt"
printf %s label-v1 > "$scratch/restored/label.txt"
test "$(verify)" = "mismatch 1"
echo 'Blocked stale ticket for row 1.'
mv "$scratch/restored/label.txt" "$scratch/held-label.txt"
cp "$scratch/files/ticket.txt" "$scratch/restored/ticket.txt"
test "$(verify)" = "missing 2"
echo 'Blocked missing label for row 2.'
tar -C "$scratch/restored" -xf "$scratch/files.tar"
test "$(verify)" = "verified"
echo 'Ordered Postgres rows matched. Both restored file hashes matched their rows.'
