#!/usr/bin/env bash
set -euo pipefail
db="floo-column-rename-$$"
trap 'docker rm -fv "$db" >/dev/null 2>&1 || true' EXIT
docker run --rm -d --network none --name "$db" -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine >/dev/null
for _ in {1..30}; do
  if docker exec "$db" pg_isready -q -h 127.0.0.1; then break; fi
  sleep 1
done
docker exec "$db" pg_isready -q -h 127.0.0.1
sql() { docker exec -i "$db" psql -XqAt -v ON_ERROR_STOP=1 -U postgres "$@"; }
sql <<'SQL'
CREATE TABLE products (id INT PRIMARY KEY, name TEXT NOT NULL);
INSERT INTO products VALUES (1, 'legacy row');
BEGIN;
SET LOCAL lock_timeout = '2s';
ALTER TABLE products ADD COLUMN display_name TEXT;
CREATE FUNCTION copy_product_name() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'INSERT' THEN
    NEW.name := COALESCE(NEW.name, NEW.display_name);
    NEW.display_name := COALESCE(NEW.display_name, NEW.name);
  ELSIF NEW.name IS DISTINCT FROM OLD.name AND NEW.display_name IS NOT DISTINCT FROM OLD.display_name THEN
    NEW.display_name := NEW.name;
  ELSIF NEW.display_name IS DISTINCT FROM OLD.display_name AND NEW.name IS NOT DISTINCT FROM OLD.name THEN
    NEW.name := NEW.display_name;
  END IF;
  IF NEW.display_name IS DISTINCT FROM NEW.name THEN
    RAISE EXCEPTION 'product name columns must match';
  END IF;
  RETURN NEW;
END
$$;
CREATE TRIGGER copy_product_name BEFORE INSERT OR UPDATE OF name, display_name ON products
FOR EACH ROW EXECUTE FUNCTION copy_product_name();
COMMIT;
UPDATE products SET display_name = name WHERE display_name IS NULL;
SQL
# Old and bridge releases read different columns while both write the old one.
sql -c "UPDATE products SET name = 'old writer' WHERE id = 1;
        INSERT INTO products (id,name) VALUES (2,'bridge writer');"
for column in name display_name; do
  test "$(sql -c "SELECT $column FROM products ORDER BY id")" = $'old writer\nbridge writer'
done
# The final release can write the new column before the old release drains.
sql -c "INSERT INTO products (id,display_name) VALUES (3,'final writer');
        UPDATE products SET display_name = 'final updated' WHERE id = 2;"
for column in name display_name; do
  test "$(sql -c "SELECT $column FROM products ORDER BY id")" = $'old writer\nfinal updated\nfinal writer'
done
# Drop the old column only once old readers and writers have drained.
sql <<'SQL'
BEGIN;
SET LOCAL lock_timeout = '2s';
DROP TRIGGER copy_product_name ON products;
ALTER TABLE products ALTER COLUMN display_name SET NOT NULL, DROP COLUMN name;
DROP FUNCTION copy_product_name();
COMMIT;
INSERT INTO products (id,display_name) VALUES (4,'after contract');
SQL
test "$(sql -c 'SELECT display_name FROM products ORDER BY id')" = $'old writer\nfinal updated\nfinal writer\nafter contract'
echo 'Old and final writes agree before contract; four rows survive after contract.'
