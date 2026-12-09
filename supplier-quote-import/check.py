"""Stage synthetic quotes by supplier, product, variant and original row."""
import csv
from decimal import Decimal
import io
import sqlite3

source = """source_id,supplier,sku,variant,usd
q2,supplier-a,plate,large,21.25
q3,supplier-a,plate,small,17.50
q4,supplier-b,plate,large,22.00
q5,supplier-a,plate,large,20.00
"""

with sqlite3.connect(":memory:") as db:
    db.executescript("""
       CREATE TABLE staged (source_id TEXT PRIMARY KEY, supplier TEXT, sku TEXT,
                            variant TEXT, cents INT);
    """)
    for line in csv.DictReader(io.StringIO(source)):
        cents = Decimal(line["usd"]) * 100
        assert cents == cents.to_integral_value()
        db.execute("INSERT INTO staged VALUES (?,?,?,?,?)",
                   (line["source_id"], line["supplier"], line["sku"], line["variant"], int(cents)))
    collisions = db.execute("""
        SELECT supplier,sku,variant FROM staged GROUP BY supplier,sku,variant
        HAVING count(DISTINCT cents) > 1
    """).fetchall()
    assert collisions == [("supplier-a", "plate", "large")]
    assert db.execute("""SELECT source_id FROM staged WHERE supplier='supplier-a'
                         AND variant='large' ORDER BY source_id""").fetchall() == [("q2",), ("q5",)]
    assert db.execute("SELECT count(*) FROM staged").fetchone() == (4,)
    print("Four rows retained; conflicting same-supplier variant q2/q5 held for review.")
