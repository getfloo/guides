"""Local test_decoding example for a table with exactly two integer columns."""
import json
from pathlib import Path
import re
import subprocess

from db import check, sql


def read(db, through=None):
    # Peek one whole transaction. The consuming call is bounded to its commit,
    # even if the publisher has subsequently committed another transaction.
    query = ("pg_logical_slot_peek_changes('ship',NULL,1)" if through is None
             else f"pg_logical_slot_get_changes('ship','{through}',NULL)")
    text = sql(db, f"SELECT lsn,data FROM {query};")
    if not text:
        return None
    rows = text.splitlines()
    check("|BEGIN " in rows[0] and "|COMMIT " in rows[-1], "not one transaction")
    end = rows[-1].split("|")[0]
    check(re.fullmatch(r"[0-9A-F]+/[0-9A-F]+", end), "unexpected LSN")
    events = []
    for row in rows[1:-1]:
        match = re.fullmatch(r"table public.changes: INSERT: event\[integer\]:(\d+) "
                             r"units\[integer\]:(\d+)", row.split("|", 1)[1])
        check(match, "unexpected row")
        events.append(list(map(int, match.groups())))
    return end, events


def apply(batch):
    lsn, events = batch
    return f"SELECT apply_batch('{lsn}', '{json.dumps(events)}');"


def connector(db):
    sql(db, "CREATE DATABASE warehouse;")
    dest = db + ["-d", "warehouse"]
    sql(dest, Path(__file__).with_name("warehouse.sql").read_text())
    sql(db, """CREATE TABLE changes(event int PRIMARY KEY, units int NOT NULL);
               SELECT slot_name FROM pg_create_logical_replication_slot('ship','test_decoding');
               INSERT INTO changes VALUES(11,4),(12,5);""")
    cursor = "SELECT confirmed_flush_lsn FROM pg_replication_slots WHERE slot_name='ship';"
    before = sql(db, cursor)
    first = read(db)
    check(first and first[1] == [[11, 4], [12, 5]], "incomplete first batch")
    status = "SELECT through_lsn,total,(SELECT count(*) FROM received) FROM progress;"
    sql(dest, "BEGIN;" + apply(first) + "ROLLBACK;")
    check(sql(dest, status) == "0/0|0|0", "checkpoint escaped rollback")
    sql(dest, apply(first))  # Commit, then lose the acknowledgement.
    sql(db, "INSERT INTO changes VALUES(13,6);")
    again = read(db)
    check(sql(db, cursor) == before, "ack advanced before receipt")
    check(again == first, "lost a pending transaction")
    sql(dest, apply(again))
    saved = f"{first[0]}|9|2"
    check(sql(dest, status) == saved, "counted replay twice")
    check(read(db, first[0]) == first, "ack consumed a later write")
    check(sql(db, cursor) == first[0], "not at first commit")
    second = read(db)
    check(second and second[1] == [[13, 6]], "lost later write")
    bad = (second[0], [[13, 6], [11, 99]])
    failed = subprocess.run(dest, input=apply(bad), text=True, capture_output=True, timeout=10)
    check(failed.returncode and "changed event" in failed.stderr and sql(dest, status) == saved,
          "conflict changed checkpoint")
    sql(dest, apply(second))
    check(read(db, second[0]) == second and read(db) is None, "publisher still pending")
    sql(dest, apply(first))
    check(sql(dest, status) == f"{second[0]}|15|3", "old message changed progress")
    print("2 events replayed, total stayed 9, next event brought 15, stale replay kept checkpoint")
