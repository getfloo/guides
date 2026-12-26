"""Compare job locks and customer leases on one network-isolated local database."""
from pathlib import Path

from check import IMAGE, check, postgres, session, sql, wait_for


def overlap(db, query, expected):
    first = session(db, "first", "BEGIN; " + query)
    try:
        wait_for(db, """SELECT FROM pg_stat_activity
                        WHERE application_name='first' AND state='idle in transaction'""")
        second = sql(db, "SET statement_timeout='3s'; " + query)
    finally:
        out, err = first.communicate("COMMIT;\n", timeout=10)
    check(first.returncode == 0, err)
    check((out.strip(), second) == expected, (out, second))


def run(db):
    check(sql(db, "SHOW server_version_num;") == "190000", "expected Postgres 19.0")
    sql(db, Path(__file__).with_suffix(".sql").read_text())
    overlap(db, """SELECT customer, job FROM exports WHERE result IS NULL
                   ORDER BY queued LIMIT 1 FOR UPDATE SKIP LOCKED;""", ("A|1", "A|2"))
    overlap(db, "SELECT * FROM claim(0);", ("A|1|1", "B|1|2"))
    check(not sql(db, "SELECT * FROM claim(9);"), "double claim after commit")
    print("job locks: A1 A2, customer leases: A1 B1, third claim empty")

    check(sql(db, """SELECT publish('B',1,1,9,'foreign');
                     SELECT publish('A',1,2,9,'foreign');""") == "f\nf",
          "lease crossed customers with matching job numbers")
    old = "SELECT publish('A',1,1,10,'late');"
    check(sql(db, old) == "f", "expiry boundary accepted")
    check(sql(db, "SELECT * FROM claim(10);") == "A|1|3", "wrong recovery")
    check(sql(db, """SELECT publish('A',1,1,11,'stale');
                     SELECT publish('A',2,3,11,'wrong job');""") == "f\nf",
          "stale or mismatched result accepted")

    save = "SELECT publish('A',1,3,12,'report-2');"
    check(sql(db, "BEGIN; " + save + " ROLLBACK;") == "t", "rollback setup")
    check(sql(db, save + save) == "t\nf", "lost or repeated publication")
    check(sql(db, "SELECT * FROM claim(13);") == "A|2|4", "next export blocked")
    check(sql(db, "SELECT customer,job,result FROM exports ORDER BY queued;") ==
          "A|1|report-2\nA|2|\nA|3|\nB|1|", "wrong report published")
    print("A1 reclaimed, one result after rollback and retry, A2 next")


if __name__ == "__main__":
    with postgres(image=IMAGE) as db:
        run(db)
