"""Reproduce a report or approval decision in disposable local Postgres 17."""
import argparse
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "field-checks"))
from db import check, postgres, sql
from kits import session, wait_for


def held(db, name, statements):
    proc = session(db, "starting", "BEGIN ISOLATION LEVEL READ COMMITTED; " + statements
                   + f" SET LOCAL application_name='{name}';")
    wait_for(db, f"""SELECT FROM pg_stat_activity
                     WHERE application_name='{name}' AND state='idle in transaction'""")
    return proc


def finish(proc, statements="COMMIT;"):
    result, err = proc.communicate(statements + "\n", timeout=12)
    check(proc.returncode == 0, err)
    return result.strip()


def denied(db, stmt, code):
    res = subprocess.run(db, input=stmt, text=True, capture_output=True, timeout=10)
    check(res.returncode != 0 and code in res.stderr, f"expected {code}: {res.stderr}")


def cases(db):
    sql(db, (HERE / "cases.sql").read_text())
    for run in (3, 4):
        denied(db, f"SELECT freeze(1,{run});", "no common manifest")
    sql(db, "SELECT freeze(1,2);")
    summary = """
        SELECT count(*), count(b-a), count(*) FILTER (WHERE a IS NULL AND b IS NULL),
               round(avg(b-a),2),
               round(avg(coalesce(b,0)-coalesce(a,100)),2),
               round(avg(coalesce(b,100)-coalesce(a,0)),2)
        FROM frozen WHERE baseline=1 AND candidate=2;
    """
    expected = "4|1|1|5.00|-46.25|53.75"
    check(sql(db, summary) == expected, "wrong coverage or bounds")
    sql(db, "INSERT INTO scores VALUES(1,4,100),(2,4,0);")
    denied(db, "SELECT freeze(1,2);", "23505")
    check(sql(db, summary) == expected, "late results changed the comparison")
    print("1 of 4 paired, 1 absent from both, paired +5, possible full mean -46.25 to +53.75")


def filing(db):
    sql(db, (HERE / "filing.sql").read_text())
    start = "SELECT start_report(7); SELECT post_line(7,1);"
    end = "SELECT post_line(7,2);"
    sql(db, "BEGIN;" + start + "ROLLBACK;")
    check(sql(db, "SELECT count(*) FROM filings;") == "0", "partial filing")
    change = held(db, "correction", "INSERT INTO rates VALUES(2,'2026-04-10 11:59Z',1.20);")
    writer = held(db, "filing", start)
    finish(change)
    # A fresh statement can now see revision 2. The report must stay on 1.
    check(finish(writer, "SELECT max(rev) FROM rates;" + end + "COMMIT;") == "2",
          "correction did not commit between lines")
    sql(db, "BEGIN;" + start + end + "COMMIT;")
    totals = sql(db, """
        SELECT f.rev,count(*),sum(l.usd),sum(round(l.eur*(
            SELECT r.rate FROM rates r WHERE r.recorded<=f.filed_at
            ORDER BY r.recorded DESC,r.rev DESC LIMIT 1),2))
        FROM filings f JOIN filed_lines l USING(id) GROUP BY f.rev;
    """)
    check(totals == "1|2|22.12|24.12", "filing mixed revisions or rewrote lines")
    print("revision 2 visible before line 2, filing retained revision 1 and 22.12, replay by time 24.12")


def approval(db):
    sql(db, (HERE / "approval.sql").read_text())
    migration = (HERE / "migrate.sql").read_text()
    inspect = """
        SELECT string_agg(column_name,',' ORDER BY ordinal_position)
        FROM information_schema.columns WHERE table_schema='public' AND table_name='receipts';
        SELECT to_jsonb(r) FROM receipts r ORDER BY revision;
    """
    original = sql(db, inspect)
    denied(db, migration, "wrong target or missing fixture")
    sql(db, "CREATE DATABASE preview TEMPLATE postgres;")
    preview = db + ["-d", "preview"]
    sql(preview, "DELETE FROM rehearsal;")
    denied(preview, migration, "wrong target or missing fixture")
    sql(preview, "INSERT INTO rehearsal VALUES('purchase-v2-test');")
    denied(preview, migration.replace("COMMIT;", "SELECT 1/0; COMMIT;"), "22012")
    check(sql(preview, inspect) == original, "failed migration changed the preview")
    sql(preview, migration)
    # Use a separate login, not the owner that ran the migration.
    role = preview + ["-U", "recorder"]
    check(sql(role, "SELECT current_user;") == "recorder", "wrong login")
    denied(role, "INSERT INTO receipts VALUES(41,3,7,8100,NULL);", "23514")
    insert = "INSERT INTO receipts VALUES(41,3,7,8100,'revised quote');"
    sql(role, insert)
    denied(role, insert, "23505")
    for stmt in ("UPDATE receipts SET cents=1;", "DELETE FROM receipts;",
                 "TRUNCATE receipts;", "SELECT * FROM receipts;"):
        denied(role, stmt, "42501")
    rows = sql(preview, """SELECT request,revision,reviewer,cents,reason
                          FROM receipts ORDER BY revision;""")
    check(rows == "41|2|5|7400|\n41|3|7|8100|revised quote", "wrong preview history")
    check(sql(db, inspect) == original, "source schema or records changed")
    print("source unchanged, preview revisions 2 and 3, recorder denied update/delete/truncate/read")


def parallel(db):
    sql(db, """CREATE TABLE orders(id int PRIMARY KEY, cents int NOT NULL);
               INSERT INTO orders VALUES(1,100),(2,200);""")
    begin = "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY; "
    leader = session(db, "leader", begin + "SELECT pg_export_snapshot();")
    token = leader.stdout.readline().strip()
    check(token and all(c in "0123456789ABCDEFabcdef-" for c in token), "no exported snapshot")
    start = begin + f"SET TRANSACTION SNAPSHOT '{token}'; "
    left = session(db, "starting", start + "SELECT cents FROM orders WHERE id=1;"
                   " SET LOCAL application_name='left_part';")
    wait_for(db, """SELECT FROM pg_stat_activity WHERE application_name='left_part'
                    AND state='idle in transaction'""")
    # Move 50 cents between rows in one committed write.
    sql(db, "UPDATE orders SET cents=CASE id WHEN 1 THEN 50 ELSE 250 END;")
    right = session(db, "starting", start + "SET LOCAL application_name='right_part';")
    wait_for(db, """SELECT FROM pg_stat_activity WHERE application_name='right_part'
                    AND state='idle in transaction'""")
    finish(leader)
    # Existing importers keep their snapshot. A new importer must fail.
    denied(db, start, "42704")
    a = int(finish(left))
    b = int(finish(right, "SELECT cents FROM orders WHERE id=2; COMMIT;"))
    latest = int(sql(db, "SELECT cents FROM orders WHERE id=2;"))
    check((a, b, latest) == (100, 200, 250), "workers mixed versions")
    check(sql(db, "SELECT sum(cents) FROM orders;") == "300", "writer changed total")
    print(f"shared snapshot {a+b}, independent reads {a+latest}, late import rejected")


if __name__ == "__main__":
    modes = {"cases": cases, "filing": filing, "approval": approval, "parallel": parallel}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=modes)
    choice = parser.parse_args().case
    with postgres() as conn:
        modes[choice](conn)
