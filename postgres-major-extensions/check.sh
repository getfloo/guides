#!/usr/bin/env bash
set -euo pipefail
old="floo-pg16-$$"
new="floo-pg17-$$"
scratch=$(mktemp -d)
trap 'docker rm -fv "$old" "$new" >/dev/null 2>&1 || true; rm -rf "$scratch"' EXIT
boot() {
  docker run --rm -d --network none --name "$1" -e POSTGRES_HOST_AUTH_METHOD=trust "$2" >/dev/null
  for _ in {1..30}; do
    if docker exec "$1" pg_isready -q -h 127.0.0.1; then break; fi
    sleep 1
  done
  docker exec "$1" pg_isready -q -h 127.0.0.1
}
sql() { local db=$1; shift; docker exec -i "$db" psql -XqAt -v ON_ERROR_STOP=1 -U postgres "$@"; }
boot "$old" postgres:16-alpine
boot "$new" postgres:17-alpine
sql "$old" <<'SQL'
CREATE EXTENSION pgcrypto;
CREATE TABLE items(id INT PRIMARY KEY, payload TEXT);
INSERT INTO items VALUES(1, 'synthetic row'), (2, 'another row');
SQL
docker exec "$old" pg_dump -U postgres --no-owner --no-privileges postgres > "$scratch/source.sql"
sql "$new" < "$scratch/source.sql"
for instance in "$old" "$new"; do
  test "$(sql "$instance" -c "SELECT count(*) FROM pg_extension WHERE extname='pgcrypto'")" = 1
  sql "$instance" -c "SELECT id, encode(digest(payload,'sha256'),'hex') FROM items ORDER BY id" > "$scratch/$instance.rows"
done
cmp "$scratch/$old.rows" "$scratch/$new.rows"
echo 'Two ordered rows and their pgcrypto digests match across Postgres 16 and 17.'
