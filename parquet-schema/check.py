"""Replay an artifact producer and an import gate on synthetic data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3

import pyarrow as pa
import pyarrow.parquet as pq

CONTRACT = pa.schema([("sku", pa.string()), ("quantity", pa.int64())])


def import_file(path, db):
    pf = pq.ParquetFile(path)
    actual = pf.schema_arrow
    if not actual.equals(CONTRACT, check_metadata=False):
        expected_fields = {f.name: f for f in CONTRACT}
        actual_fields = {f.name: f for f in actual}
        differences = [
            f"{name}: expected {expected_fields.get(name)}, got {actual_fields.get(name)}"
            for name in sorted(expected_fields.keys() | actual_fields.keys())
            if expected_fields.get(name) != actual_fields.get(name)
        ]
        raise ValueError("; ".join(differences) or "field order differs")
    with db:
        for batch in pf.iter_batches(batch_size=128):
            db.executemany(
                "INSERT INTO inventory VALUES (:sku, :quantity)", batch.to_pylist()
            )


with TemporaryDirectory() as scratch, sqlite3.connect(":memory:") as db:
    good, bad = (Path(scratch) / f"{name}.parquet" for name in ("good", "bad"))
    pq.write_table(pa.table({"sku": ["demo"], "quantity": [3]}, schema=CONTRACT), good)
    pq.write_table(pa.table({"sku": ["bad"], "quantity": ["three"]}), bad)
    db.execute("CREATE TABLE inventory (sku TEXT PRIMARY KEY, quantity INTEGER NOT NULL)")
    try:
        import_file(bad, db)
    except ValueError as exc:
        assert "quantity" in str(exc) and "int64" in str(exc) and "string" in str(exc)
        print(exc)
    else:
        raise AssertionError("incompatible file was accepted")
    assert db.execute("SELECT count(*) FROM inventory").fetchone() == (0,)
    import_file(good, db)
    assert db.execute("SELECT * FROM inventory").fetchall() == [("demo", 3)]
    print("Rejected changed schema before writes; loaded exactly one valid row.")
