#!/usr/bin/env bash
# Synthetic databases inside one disposable container. No connection URL accepted.
set -euo pipefail
cd "$(dirname "$0")"
scratch=$(mktemp -d)
container=
cleanup() {
  if [[ -n "$container" ]]; then docker rm -fv "$container" >/dev/null; fi
  rm -rf "$scratch"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
container=$(docker run --rm --pull=never --network none -d --label floo.example=index-retry \
  -e POSTGRES_HOST_AUTH_METHOD=trust postgres@sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73)
for _ in {1..60}; do
  if docker exec "$container" pg_isready -q -h 127.0.0.1 -U postgres; then break; fi
  sleep .25
done
docker exec "$container" pg_isready -q -h 127.0.0.1 -U postgres

sql() {
  docker exec -i "$container" psql -XqAt -U postgres -d "$db" \
    -v ON_ERROR_STOP=1 -v VERBOSITY=verbose "$@"
}
fresh() {
  db=$1
  docker exec "$container" createdb -U postgres "$db"
  sql -c 'CREATE TABLE public.receipts_probe(id int PRIMARY KEY, ref text NOT NULL)'
}
reject() {
  local reason=$1
  shift
  if "$@" >"$scratch/result" 2>&1; then
    echo "Expected failure: $reason" >&2
    exit 1
  fi
  grep -Fq "$reason" "$scratch/result" || { cat "$scratch/result" >&2; exit 1; }
}
guard() { sql < verify-index.sql; }
build='CREATE UNIQUE INDEX CONCURRENTLY receipts_ref ON public.receipts_probe(ref)'
retry='CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS receipts_ref ON public.receipts_probe(ref)'

fresh broken
sql -c "INSERT INTO public.receipts_probe VALUES (1,'A'),(2,'A')"
reject 23505 sql -c "$build"
before=$(sql -c "SELECT 'public.receipts_ref'::regclass::oid")
sql -c "$retry"
test "$before" = "$(sql -c "SELECT 'public.receipts_ref'::regclass::oid")"
reject 'unusable index' guard
grep -F 'valid=f ready=f live=t unique=t' "$scratch/result"
echo 'PASS: retry exited 0 and kept the invalid index.'

# Only this isolated fixture has a known correction and no other writers.
# Never use this cleanup as a production repair script.
sql -c 'DROP INDEX CONCURRENTLY public.receipts_ref'
sql -c "UPDATE public.receipts_probe SET ref='B' WHERE id=2"
sql -c "$build"
guard
sql -c "INSERT INTO public.receipts_probe VALUES (3,'C')"
test "$(sql -c "SELECT string_agg(ref,',' ORDER BY id) FROM public.receipts_probe")" = A,B,C
reject 23505 sql -c "INSERT INTO public.receipts_probe VALUES (4,'C')"
echo 'PASS: corrected index accepted a new reference and rejected a duplicate.'

fresh wrongkey
sql -c 'CREATE UNIQUE INDEX receipts_ref ON public.receipts_probe(id)'
sql -c "$retry"
reject 'wrong definition' guard
grep -F 'valid=t ready=t live=t unique=t' "$scratch/result"
echo 'PASS: retry exited 0 but indexed id instead of ref.'

fresh wrongtable
sql -c 'CREATE TABLE public.unrelated(ref text);
        CREATE UNIQUE INDEX receipts_ref ON public.unrelated(ref)'
sql -c "$retry"
reject 'wrong definition' guard
echo 'PASS: same name on the wrong table rejected.'

fresh wrongschema
sql -c 'CREATE SCHEMA shadow;
        CREATE TABLE shadow.receipts_probe(ref text);
        CREATE UNIQUE INDEX receipts_ref ON shadow.receipts_probe(ref)'
reject 'missing index' guard
echo 'PASS: the index in another schema cannot satisfy the check.'

fresh building
reject 'missing index' guard
mkfifo "$scratch/writer"
sql < "$scratch/writer" >"$scratch/written" &
writer=$!
exec 3>"$scratch/writer"
echo "BEGIN; INSERT INTO public.receipts_probe VALUES (1,'A') RETURNING id;" >&3
for _ in {1..60}; do
  if grep -qx 1 "$scratch/written"; then break; fi
  sleep .1
done
grep -qx 1 "$scratch/written"
sql -c "$build" 3>&- </dev/null &
builder=$!
for _ in {1..60}; do
  busy=$(sql -c "SELECT count(*) FROM pg_stat_progress_create_index
    WHERE relid='public.receipts_probe'::regclass
    AND phase='waiting for writers before build'")
  if [[ "$busy" = 1 ]]; then break; fi
  sleep .1
done
test "$busy" = 1
reject 'active build' guard
echo 'COMMIT;' >&3
exec 3>&-
wait "$writer"
wait "$builder"
guard
echo 'PASS: active build left alone, then verified after the writer committed.'
