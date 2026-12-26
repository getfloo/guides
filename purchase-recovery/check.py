"""Exercise one purchase failure on a disposable local Postgres 17 server."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "field-checks"))
from db import check, postgres, sql
from kits import session, wait_for


def held(db, name, statements):
    proc = session(db, name, "BEGIN ISOLATION LEVEL READ COMMITTED; " + statements)
    wait_for(db, f"""SELECT FROM pg_stat_activity
                     WHERE application_name='{name}' AND state='idle in transaction'""")
    return proc


def finish(proc, statements="COMMIT;"):
    result, err = proc.communicate(statements + "\n", timeout=12)
    check(proc.returncode == 0, err)
    return result.strip()


def waiting(db, name, statement, owner):
    proc = session(db, name, "BEGIN ISOLATION LEVEL READ COMMITTED; " + statement + " COMMIT;")
    wait_for(db, f"""SELECT FROM pg_stat_activity a,pg_stat_activity b
                    WHERE a.application_name='{owner}' AND b.application_name='{name}'
                      AND a.pid=ANY(pg_blocking_pids(b.pid))""")
    return proc


def access(db):
    sql(db, (HERE / "access.sql").read_text())
    read = "SELECT may_read(7,'book');"
    check(sql(db, "SELECT revoke_source(7,'order');" + read) == "t", "lost membership")
    revoke = "SELECT revoke_source(7,'membership');"
    for outcome, expected in [("ROLLBACK;", "t"), ("COMMIT;", "f")]:
        writer = held(db, "expiry", revoke)
        reader = waiting(db, "file_read", read, "expiry")
        finish(writer, outcome)
        check(finish(reader, "") == expected, "used a stale membership")
    check(sql(db, read + "SELECT may_read(8,'book'); SELECT may_read(8,'extra');")
          == "f\nt\nf", "wrong buyer or edition")
    print("refund kept membership, rollback allowed, committed expiry denied, other buyer allowed")


def checkout(db):
    sql(db, (HERE / "checkout.sql").read_text())
    buy = "SELECT reserve(11,7,'a',7,1);"
    writer = held(db, "checkout", buy)
    reader = waiting(db, "retry", buy, "checkout")
    finish(writer)  # Lose this response.
    check(finish(reader, "") == "500", "retry lost its original price")
    sql(db, "UPDATE offers SET revision=2,cents=600 WHERE shop=11;")
    check(sql(db, buy + """SELECT reserve(11,7,'a',7,2);
                            SELECT reserve(11,7,'a',9,1);
                            SELECT reserve(11,7,'b',7,1);""")
          == "500\nconflict\nconflict\nunavailable", "stale cart or changed request accepted")
    fresh = "SELECT reserve(11,7,'c',7,2);"
    sql(db, "BEGIN;" + fresh + "ROLLBACK;")
    check(sql(db, "SELECT stock,(SELECT count(*) FROM receipts) FROM offers WHERE shop=11;")
          == "1|2", "rollback leaked a receipt or stock change")
    check(sql(db, fresh + fresh + buy + """SELECT reserve(11,8,'a',7,2);
                                          SELECT reserve(12,7,'a',7,1);""")
          == "600\n600\n500\nunavailable\n700", "scope or sold-out replay error")
    check(sql(db, "SELECT shop,stock FROM offers ORDER BY shop;") == "11|0\n12|8", "bad stock")
    print("retry 500, stale cart rejected, repriced sale 600, stocks 0 and 8")


def repair(db):
    sql(db, (HERE / "repair.sql").read_text())
    sql(db, "CREATE DATABASE historical TEMPLATE postgres;")
    source = db + ["-d", "historical"]
    sql(source, """INSERT INTO purchases VALUES(11,101,7,900);
                   INSERT INTO items VALUES(11,101,2,'ink',400),(11,101,1,'pen',500);""")
    read = "SELECT to_jsonb(b) FROM bundles b WHERE shop=11 AND id=101;"
    snapshot = sql(source, read)
    # Hex keeps the local test data separate from psql quoting rules.
    data = f"convert_from(decode('{snapshot.encode().hex()}','hex'),'UTF8')::jsonb"
    sql(db, """INSERT INTO purchases VALUES(11,102,7,600),(12,101,8,500);
               INSERT INTO items VALUES(11,102,1,'card',600),(12,101,1,'book',500);""")
    neighbors = "SELECT to_jsonb(b) FROM bundles b WHERE (shop,id)<>(11,101) ORDER BY shop,id;"
    original = sql(db, neighbors)
    run = f"SELECT repair(11,101,{data});"
    check(sql(db, f"SELECT repair(12,101,{data}); SELECT repair(11,101,{data} #- '{{lines,1}}');")
          == "invalid\ninvalid", "wrong shop or missing line accepted")
    sql(db, "BEGIN;" + run + "ROLLBACK;")
    check(not sql(db, read), "order escaped rollback")
    writer = held(db, "repair", run)
    reader = waiting(db, "repeat", run, "repair")
    check(finish(writer) == "restored" and finish(reader, "") == "already present",
          "simultaneous repairs disagreed")
    check(sql(db, read) == snapshot, "lines changed")
    sql(db, "UPDATE items SET sku='pad' WHERE shop=11 AND id=101 AND line=2;")
    changed = sql(db, read)
    check(sql(db, run) == "review" and sql(db, read) == changed, "same total hid a changed item")
    check(sql(db, neighbors) == original, "unrelated purchase changed")
    print("2 lines restored once, different item at 900 cents flagged, adjacent orders unchanged")


if __name__ == "__main__":
    cases = {"access": access, "checkout": checkout, "repair": repair}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=cases)
    case = parser.parse_args().case
    with postgres() as conn:
        cases[case](conn)
