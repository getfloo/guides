"""Index synthetic catalog rows and check ranking, filters, and safe query parsing."""
import re
import sqlite3


def search(db, query, category):
    tokens = re.findall(r"[^\W_]+", query, flags=re.UNICODE)[:8]
    if not tokens:
        return []
    match = " AND ".join(f'"{token}"' for token in tokens)
    return db.execute(
        """SELECT sku FROM catalog
           WHERE catalog MATCH ? AND category = ? AND active = 1
           ORDER BY bm25(catalog, 8, 2, 0, 0, 0), sku LIMIT 20""",
        (match, category),
    ).fetchall()


with sqlite3.connect(":memory:") as db:
    db.execute(
        "CREATE VIRTUAL TABLE catalog USING fts5(title, description, "
        "sku UNINDEXED, category UNINDEXED, active UNINDEXED)"
    )
    db.executemany(
        "INSERT INTO catalog VALUES (?, ?, ?, ?, ?)",
        [
            ("Blue travel mug", "insulated steel", "A1", "drinkware", 1),
            ("Travel tumbler", "blue steel mug", "B2", "drinkware", 1),
            ("Blue mug", "enamel", "C3", "drinkware", 0),
            ("Blue mug", "ceramic ornament", "D4", "decor", 1),
        ],
    )
    assert search(db, 'blue "mug"', "drinkware") == [("A1",), ("B2",)]
    assert search(db, "blue mug", "decor") == [("D4",)]
    assert search(db, "blue OR mug", "drinkware") == []
    assert search(db, '"" - ?', "drinkware") == []
    print("Ranked title match first; filtered inactive and other-category rows.")
