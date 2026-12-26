"""Synthetic recovery checks. No service credentials or external database URLs."""
import argparse
import subprocess
from datetime import datetime, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "field-checks"))
from db import check, postgres, sql
from kits import session, wait_for


def finish(proc, end=""):
    out, err = proc.communicate(end, timeout=20)
    check(proc.returncode == 0, err)
    return out.strip()


def blocked(db, waiter, holder):
    # Session labels are constants, unique within this disposable cluster.
    wait_for(db, f"""SELECT FROM pg_stat_activity a, pg_stat_activity b
        WHERE a.application_name='{waiter}' AND b.application_name='{holder}'
          AND b.pid = ANY(pg_blocking_pids(a.pid))""")


def detach(db):
    sql(db, """
        CREATE TABLE readings(day date, units int) PARTITION BY RANGE(day);
        CREATE TABLE expired PARTITION OF readings FOR VALUES FROM ('2019-02-01') TO ('2019-03-01');
        CREATE TABLE current_month PARTITION OF readings FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');
        INSERT INTO readings VALUES ('2019-02-28',7);
    """)
    status = """SELECT inhdetachpending FROM pg_inherits
        WHERE inhparent='public.readings'::regclass AND inhrelid='public.expired'::regclass;"""
    check(sql(db, status) == "f", "wrong initial partition")
    reader = session(db, "old_reader", "BEGIN; SELECT sum(units) FROM readings;")
    wait_for(db, "SELECT FROM pg_stat_activity WHERE application_name='old_reader' AND state='idle in transaction'")
    task = session(db, "retire", "ALTER TABLE readings DETACH PARTITION expired CONCURRENTLY;")
    blocked(db, "retire", "old_reader")
    check(sql(db, status) == "t", "first phase did not commit")
    # Only cancel this fixture's blocked DDL on the isolated server.
    check(sql(db, """SELECT pg_cancel_backend(pid) FROM pg_stat_activity
        WHERE application_name='retire' AND state='active' AND wait_event_type='Lock';""") == "t",
        "missed the wait")
    _, err = task.communicate(timeout=10)
    check(task.returncode != 0 and "57014" in err, f"expected cancellation: {err}")
    check(sql(db, status) == "t", "missing pending detach after cancellation")
    sql(db, "SET lock_timeout='2s'; INSERT INTO readings VALUES ('2026-03-01',9);")
    check(finish(reader, "COMMIT;\n") == "7", "reader result changed")
    check(sql(db, status) == "t", "expected pending partition before finalizing")
    sql(db, "SET lock_timeout='2s'; ALTER TABLE public.readings DETACH PARTITION public.expired FINALIZE;")
    check(sql(db, status) == "", "still attached")
    check(sql(db, "SELECT units FROM readings; SELECT units FROM expired;") == "9\n7",
          "unexpected parent or detached data")
    print("detach: canceled in phase two, current insert committed, parent 9, detached 7")


def deleted(db):
    # The customer registry survives because only the disconnected copy is rewound.
    sql(db, """
        CREATE TABLE customers(id int PRIMARY KEY, removed boolean NOT NULL DEFAULT false);
        CREATE TABLE orders(id int PRIMARY KEY, customer int NOT NULL REFERENCES customers);
        CREATE TABLE items(order_id int PRIMARY KEY REFERENCES orders ON DELETE CASCADE, qty int NOT NULL);
        INSERT INTO customers(id) VALUES (7),(8);
        INSERT INTO orders VALUES (101,7),(102,8);
        INSERT INTO items VALUES (101,2),(102,3);
    """)
    docker = db[:db.index("psql")]
    dump = subprocess.check_output(docker + ["pg_dump", "-U", "postgres", "postgres"], text=True)
    sql(db, "CREATE DATABASE recovered;")
    copy = db + ["-d", "recovered"]
    sql(copy, dump)
    sql(db, "DELETE FROM orders;")
    staged = sql(copy, """SELECT o.id, o.customer, i.qty FROM orders o JOIN items i
                       ON i.order_id=o.id ORDER BY o.id;""")
    check(staged == "101|7|2\n102|8|3", "unexpected source rows")
    # Only synthetic integer triples can enter this local repair.
    rows = ",".join(str(tuple(map(int, line.split("|")))) for line in staged.splitlines())
    repair = f"""
        BEGIN ISOLATION LEVEL READ COMMITTED;
        CREATE TEMP TABLE old(id int PRIMARY KEY, customer int, qty int) ON COMMIT DROP;
        INSERT INTO old VALUES {rows};
        WITH eligible AS (
            SELECT o.* FROM old o JOIN customers c ON c.id=o.customer
            WHERE NOT c.removed ORDER BY c.id FOR UPDATE OF c
        ), repaired AS (
            INSERT INTO orders SELECT id,customer FROM eligible
            ON CONFLICT (id) DO NOTHING RETURNING id
        )
        INSERT INTO items SELECT id,qty FROM eligible JOIN repaired USING(id);
        COMMIT;
    """
    removal = session(db, "remove_user", """BEGIN;
        UPDATE customers SET removed=true WHERE id=7;
        DELETE FROM orders WHERE customer=7;""")
    wait_for(db, "SELECT FROM pg_stat_activity WHERE application_name='remove_user' AND state='idle in transaction'")
    replay = session(db, "repair", repair)
    blocked(db, "repair", "remove_user")
    finish(removal, "COMMIT;\n")
    finish(replay)
    sql(db, repair)  # repeat the same import after a lost reply
    check(sql(db, """SELECT o.id,customer,qty FROM orders o FULL JOIN items i ON o.id=i.order_id;
                     SELECT count(*) FROM customers WHERE removed;""") == "102|8|3\n1",
          "a removed customer's order returned or the valid repair was incomplete")
    check(sql(copy, "SELECT count(*) FROM orders;") == "2", "source copy was modified")
    print("deletion: two old orders, one removal during repair, only 102 and its item survived retry")


def instant(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.utcoffset() is None:
        raise ValueError("missing UTC offset")
    return dt.astimezone(timezone.utc)


def allowed(target, windows):
    t = instant(target)
    return set(windows) == {"sales", "warehouse"} and all(
        w["env"] == "prod" and instant(w["earliest"]) <= t <= instant(w["latest"])
        for w in windows.values()
    )


def pair(db):
    # Synthetic responses to GET .../postgres/copies/window?env=prod for two apps.
    windows = {
        "sales": dict(env="prod", earliest="2026-03-01T10:00:00Z", latest="2026-03-04T12:00:00Z"),
        "warehouse": dict(env="prod", earliest="2026-03-03T10:00:00Z", latest="2026-03-04T11:55:00Z"),
    }
    target = "2026-03-04T11:30:00Z"
    check(allowed(target, windows), "no common time")
    check(not allowed("2026-03-02T11:30:00Z", windows), "missing warehouse history")
    check(not allowed("2026-03-04T11:56:00Z", windows), "past warehouse window")
    check(not allowed(target, {**windows, "sales": dict(windows["sales"], env="dev")}),
          "mixed environments")
    sql(db, "CREATE DATABASE sales; CREATE DATABASE warehouse;")
    sales, warehouse = db + ["-d", "sales"], db + ["-d", "warehouse"]
    # Each row is a full revision of one single-item order. Time is explicit fixture data.
    for conn in (sales, warehouse):
        sql(conn, """
            CREATE TABLE changes(id int, rev int, sku text, qty int, recorded timestamptz,
                                 PRIMARY KEY(id,rev));
            INSERT INTO changes VALUES (101,1,'pen',1,'2026-03-04 11:00Z');
        """)
    sql(sales, "INSERT INTO changes VALUES (101,2,'pen',3,'2026-03-04 11:29Z');")
    sql(warehouse, "INSERT INTO changes VALUES (101,2,'pen',3,'2026-03-04 11:31Z');")

    def snapshot(conn, at):
        check(allowed(at, windows), "outside prod windows")
        return sql(conn, f"""SELECT DISTINCT ON (id) id,rev,sku,qty FROM changes
            WHERE recorded <= '{instant(at).isoformat()}' ORDER BY id,rev DESC;""")

    expected = "101|2|pen|3"  # independent order receipt
    first = snapshot(sales, target), snapshot(warehouse, target)
    check(first == (expected, "101|1|pen|1"), "fixture did not split the commits")
    check(not consistent(*first, expected), "accepted a stale reservation")
    early = "2026-03-04T11:15:00Z"
    check(not consistent(snapshot(sales, early), snapshot(warehouse, early), expected),
          "both sides matched but missed the required revision")
    later = "2026-03-04T11:32:00Z"
    check(consistent(snapshot(sales, later), snapshot(warehouse, later), expected),
          "missed the matching pair")
    check(not consistent(expected, "101|2|pen|4", expected), "wrong quantity for same revision")
    sql(warehouse, "INSERT INTO changes VALUES (101,3,'pen',4,'2026-03-04 11:33Z');")
    last = "2026-03-04T11:34:00Z"
    check(not consistent(snapshot(sales, last), snapshot(warehouse, last), expected),
          "accepted an extra unit")
    print("pair: 11:15 too old, 11:30 split, 11:32 both match revision 2 and quantity 3")


def consistent(order, reservation, receipt):
    return order == reservation == receipt


if __name__ == "__main__":
    cases = {"detach": detach, "deletion": deleted, "pair": pair}
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=cases)
    case = parser.parse_args().case
    with postgres() as connection:
        cases[case](connection)
