"""Report differences and missing snapshots across two synthetic inventory feeds."""
import csv
import io
import sqlite3


def load(db, table, raw):
    rows = list(csv.DictReader(io.StringIO(raw)))
    db.executemany(f"INSERT INTO {table} VALUES (?, ?, ?)",
                   [(r["warehouse"], r["sku"], int(r["available"])) for r in rows])


with sqlite3.connect(":memory:") as db:
    for table in ("expected", "observed"):
        db.execute(f"CREATE TABLE {table} (warehouse TEXT, sku TEXT, available INT, "
                   "PRIMARY KEY (warehouse, sku))")
    load(db, "expected", "warehouse,sku,available\neast,mug,7\nwest,mug,4\nwest,bag,2\n")
    load(db, "observed", "warehouse,sku,available\neast,mug,5\nwest,mug,4\neast,hat,1\n")
    results = db.execute("""
        WITH keys AS (
          SELECT warehouse, sku FROM expected UNION SELECT warehouse, sku FROM observed
        )
        SELECT k.warehouse, k.sku,
          CASE WHEN e.available IS NULL THEN 'missing_expected'
               WHEN o.available IS NULL THEN 'missing_observed'
               ELSE 'quantity_mismatch' END,
          o.available - e.available
        FROM keys k
        LEFT JOIN expected e USING(warehouse, sku)
        LEFT JOIN observed o USING(warehouse, sku)
        WHERE e.available IS NOT o.available
        ORDER BY k.warehouse, k.sku
    """).fetchall()
    assert results == [("east", "hat", "missing_expected", None),
                       ("east", "mug", "quantity_mismatch", -2),
                       ("west", "bag", "missing_observed", None)]
    print(*results, sep="\n")
