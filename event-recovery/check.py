"""Run one synthetic event replay in an isolated local Postgres 17 container."""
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


def rollup(db):
    sql(db, (HERE / "rollup.sql").read_text())
    # Refresh has counted one event. Another writer commits before publication.
    old = held(db, "refresh", """CREATE TEMP TABLE staged AS SELECT * FROM stage_day(7,1);
                                SELECT * FROM staged;""")
    sql(db, "INSERT INTO events VALUES(7,12,1);")
    check(finish(old, "SELECT publish_day(7,1,version,n) FROM staged; COMMIT;") == "1|1\nf",
          "stale worker cleared new work")
    status = "SELECT customer,day,hits,rev,dirty FROM daily ORDER BY 1,2;"
    check(sql(db, status) == "7|1|0|2|t\n8|1|1|1|f", "lost a late event")
    # A crash before commit leaves the duty outstanding.
    sql(db, "BEGIN; SELECT refresh_day(7,1); ROLLBACK;")
    check(sql(db, status) == "7|1|0|2|t\n8|1|1|1|f", "lost work on rollback")
    check(sql(db, "SELECT refresh_day(7,1); SELECT refresh_day(7,1);") == "t\nf",
          "duplicate publication")
    check(sql(db, status) == "7|1|2|2|f\n8|1|1|1|f", "missed second event")
    # A reclassification must invalidate the old day as well as the new day.
    sql(db, "UPDATE events SET day=2 WHERE customer=7;")
    check(sql(db, "SELECT refresh_day(7,1); SELECT refresh_day(7,2);") == "t\nt",
          "missing invalidation")
    check(sql(db, status) == "7|1|0|4|f\n7|2|2|2|f\n8|1|1|1|f", "wrong corrected counts")
    print("stale count rejected, retry published 2, corrected days 0/2, other customer 1")


def delivery(db):
    sql(db, (HERE / "delivery.sql").read_text())
    check(sql(db, "SELECT receive(1,10,1,'accepted');") == "saved", "missing first scan")
    sql(db, "BEGIN; SELECT receive(1,30,3,'delivered'); ROLLBACK;")
    check(sql(db, "SELECT latest,complete_through,(SELECT count(*) FROM scans) FROM tracking;")
          == "1|1|1", "receipt escaped rollback")
    # 3 commits while 2 waits on the same shipment. The ACK for 3 gets lost.
    a = held(db, "third", "SELECT receive(1,30,3,'delivered');")
    b = session(db, "second", "SELECT receive(1,20,2,'loaded');")
    wait_for(db, """SELECT FROM pg_stat_activity a,pg_stat_activity b
                    WHERE a.application_name='third' AND b.application_name='second'
                      AND a.pid=ANY(pg_blocking_pids(b.pid))""")
    gap = "SELECT latest,status,complete_through FROM tracking;"
    check(finish(a, gap + " COMMIT;") == "saved\n3|delivered|1", "gap hidden")
    check(finish(b, "") == "saved", "scan 2 failed")
    check(sql(db, gap) == "3|delivered|3", "late arrival moved current state back")
    check(sql(db, """SELECT receive(1,30,3,'delivered');
                     SELECT receive(1,30,3,'returned');
                     SELECT receive(1,31,3,'delivered');""") == "retry\nconflict\nconflict",
          "reused receipt or position misclassified")
    sql(db, "UPDATE tracking SET leg=2, latest=0,status='transferred',complete_through=0;")
    check(sql(db, """SELECT receive(2,10,1,'accepted');
                     SELECT receive(1,40,4,'returned');""") == "saved\nhistory",
          "wrong leg")
    check(sql(db, gap + " SELECT count(*) FROM scans;") == "1|accepted|1\n5", "stale carrier")
    print("scan 3 visible with history through 1, late 2 closed gap, 2 conflicts, leg 2 intact")


def rewind(db):
    # The external consumer survives in the control database. Two local copies
    # of the same point model histories on either side of an in-place rewind.
    sql(db, """CREATE DATABASE earlier;""")
    sql(db + ["-d", "earlier"], """
      CREATE TABLE feed(pos int PRIMARY KEY, event text UNIQUE, amount int);
      INSERT INTO feed VALUES(1,'order-a',20);""")
    sql(db, "CREATE DATABASE original TEMPLATE earlier; CREATE DATABASE restored TEMPLATE earlier;")
    original, restored = (db + ["-d", name] for name in ("original", "restored"))
    sql(original, "INSERT INTO feed VALUES(2,'order-b',5);")
    sql(restored, "INSERT INTO feed VALUES(2,'order-c',8);")
    query = "SELECT pos,event,amount FROM feed ORDER BY pos;"
    check(sql(original, query) == "1|order-a|20\n2|order-b|5", "source modified")
    check(sql(restored, "SELECT event FROM feed WHERE pos>2;") == "", "invalid control")
    check(sql(restored, query) == "1|order-a|20\n2|order-c|8", "position was not reused")
    # This consumer maintains a replaceable dashboard, never a payment ledger.
    sql(db, (HERE / "consumer.sql").read_text())
    old = "SELECT epoch,pos,total FROM summary;"
    check(sql(db, old) == "1|2|25", "initial receipt")
    snapshot = sql(restored, "SELECT max(pos),sum(amount) FROM feed;")
    pos, total = map(int, snapshot.split("|"))
    rebase = f"UPDATE summary SET epoch=2,pos={pos},total={total} WHERE epoch=1;"
    sql(db, "BEGIN;" + rebase + "ROLLBACK;")
    check(sql(db, old) == "1|2|25", "partial rebase")
    sql(db, "BEGIN;" + rebase + "COMMIT;")
    check(sql(db, old) == "2|2|28", "wrong new snapshot")
    check(sql(db, "SELECT apply_delta(1,3,99);") == "f", "old worker crossed histories")
    sql(restored, "INSERT INTO feed VALUES(3,'order-d',2);")
    third = int(sql(restored, "SELECT amount FROM feed WHERE pos=3;"))
    replay = f"SELECT apply_delta(2,3,{third});"
    check(sql(db, replay + replay + old) == "t\nf\n2|3|30", "bad retry")
    check(sql(restored, "SELECT sum(amount) FROM feed;") == "30", "source mismatch")
    print("position 2 changed identity, old cursor missed it, rebuilt 25 -> 28, final 30")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["rollup", "delivery", "rewind"])
    choice = parser.parse_args().case
    with postgres() as db:
        {"rollup": rollup, "delivery": delivery, "rewind": rewind}[choice](db)
