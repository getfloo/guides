#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
db="floo-csv-staging-$$"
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
load() {
  {
    printf 'BEGIN;\n'
    printf 'CREATE TEMP TABLE stage (line_no integer GENERATED ALWAYS AS IDENTITY, external_id text, quantity text) ON COMMIT DROP;\n'
    printf 'COPY stage (external_id, quantity) FROM STDIN WITH (FORMAT CSV, HEADER true);\n'
    cat "$1"
    printf '\\.\n'
    cat merge.sql
  } | sql
}
snapshot() {
  sql -c 'SELECT external_id, quantity FROM orders ORDER BY external_id'
  sql -c 'SELECT line_no FROM import_rejects ORDER BY line_no'
}
expected=$'ORDER-01|5\nORDER-02|12\n4\n5'
load orders.csv
test "$(snapshot)" = "$expected"
load orders.csv
test "$(snapshot)" = "$expected"
printf 'external_id,quantity\nORDER-01,6\n' > "$scratch/conflict.csv"
if load "$scratch/conflict.csv" > "$scratch/errors" 2>&1; then
  echo "Expected conflicting immutable order to fail" >&2
  exit 1
fi
grep -q 'conflicting quantity for immutable external ID' "$scratch/errors"
test "$(snapshot)" = "$expected"
echo "PASS: loading the same CSV twice leaves 2 orders and 2 rejects"
echo "PASS: conflicting replay rolls back and preserves the original rows"
