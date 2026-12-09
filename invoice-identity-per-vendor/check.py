"""Dedupe a vendor invoice number without rejecting another vendor's invoice."""
import sqlite3

with sqlite3.connect(":memory:") as db:
    db.execute("CREATE TABLE inbox (vendor TEXT, number TEXT, cents INT, PRIMARY KEY(vendor,number))")

    def import_invoice(vendor, number, cents):
        with db:
            current = db.execute("SELECT cents FROM inbox WHERE vendor=? AND number=?",
                                 (vendor, number)).fetchone()
            if current:
                return "duplicate" if current[0] == cents else "review"
            db.execute("INSERT INTO inbox VALUES (?,?,?)", (vendor,number,cents))
            return "insert"

    assert import_invoice("vendor-a","INV-7",500) == "insert"
    assert import_invoice("vendor-b","INV-7",900) == "insert"
    assert import_invoice("vendor-a","INV-7",500) == "duplicate"
    assert import_invoice("vendor-a","INV-7",600) == "review"
    assert db.execute("SELECT count(*),sum(cents) FROM inbox").fetchone() == (2,1400)
print("Two vendors can reuse invoice 7; retry ignored; changed same-vendor amount needs review.")
