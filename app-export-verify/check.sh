#!/usr/bin/env bash
set -euo pipefail
scratch=$(mktemp -d)
image="floo-export-fixture:check-$$"
db="floo-export-db-$$"
trap 'docker rm -fv "$db" >/dev/null 2>&1 || true; docker image rm "$image" >/dev/null 2>&1 || true; rm -rf "$scratch"' EXIT
mkdir "$scratch/source" "$scratch/restore"
cat >"$scratch/source/Dockerfile" <<'DOCKER'
FROM python@sha256:f78d4aeebc7903c6a445e7480e2d765dc0f67e6d235564e66f1f556172e60612
COPY app.py /app.py
CMD ["python", "/app.py"]
DOCKER
printf '%s\n' 'print("fixture app starts from export")' >"$scratch/source/app.py"
docker run --rm -d --network none --name "$db" -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine >/dev/null
for _ in {1..30}; do
  if docker exec "$db" pg_isready -q -h 127.0.0.1; then break; fi
  sleep 1
done
docker exec "$db" pg_isready -q -h 127.0.0.1
sql() { docker exec -i "$db" psql -XqAt -v ON_ERROR_STOP=1 -U postgres "$@"; }
sql -c 'CREATE DATABASE before_export'
sql -c 'CREATE DATABASE restored'
sql before_export <<'SQL'
CREATE TABLE archive_rows (id int PRIMARY KEY, name text);
INSERT INTO archive_rows VALUES (2,'second'),(1,'first');
SQL
docker exec "$db" pg_dump -U postgres --no-owner --no-privileges before_export >"$scratch/source/schema-and-data.sql"
tar -C "$scratch/source" -cf "$scratch/export.tar" Dockerfile app.py schema-and-data.sql
tar -C "$scratch/restore" -xf "$scratch/export.tar"
docker build --network none -q -t "$image" "$scratch/restore" >/dev/null
test "$(docker run --rm --network none "$image")" = "fixture app starts from export"
sql restored < "$scratch/restore/schema-and-data.sql"
for instance in before_export restored; do
  sql "$instance" -c "COPY (SELECT id,name FROM archive_rows ORDER BY id) TO STDOUT WITH CSV" |
    shasum -a 256 | cut -d ' ' -f1 > "$scratch/$instance.hash"
done
cmp "$scratch/before_export.hash" "$scratch/restored.hash"
echo 'Clean archived build started and both ordered SQL row checksums match.'
