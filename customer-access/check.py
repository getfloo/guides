"""Check directory, zone and subscription decisions on a disposable local Postgres 17 server."""
import argparse
import subprocess
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "field-checks"))
from db import IMAGE, check, postgres, sql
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


def waiting(db, name, statement, owner):
    proc = session(db, name, "BEGIN ISOLATION LEVEL READ COMMITTED; " + statement + " COMMIT;")
    wait_for(db, f"""SELECT FROM pg_stat_activity a,pg_stat_activity b
                    WHERE a.application_name='{owner}' AND b.application_name='{name}'
                      AND a.pid=ANY(pg_blocking_pids(b.pid))""")
    return proc


def directory(db):
    sql(db, (HERE / "directory.sql").read_text())
    sql(db, "SELECT freeze(11,1,7,'sv',0); SELECT freeze(12,1,7,'de',0);")
    # Every call opens a new connection. The browser never holds a transaction.
    first = sql(db, "SELECT * FROM page(11,1,7,'sv',1,0);")
    check(first == "1|Zara\n2|Åke", "wrong Swedish order")
    check(sql(db, "SELECT * FROM page(12,1,7,'de',1,0);") == "2|Åke\n3|Åke",
          "wrong German order")
    sql(db, "UPDATE people SET label='Östen' WHERE team=1 AND id=1;")
    resume = "SELECT * FROM page(11,1,7,'sv',2,2);"
    check(sql(db, resume) == "3|Åke", "unstable second page")
    for args in ("11,1,8,'sv',2,2", "11,2,7,'sv',2,2", "11,1,7,'de',2,2", "11,1,7,'sv',10,2"):
        check(not sql(db, f"SELECT * FROM page({args});"), f"leaked page for {args}")
    sql(db, "UPDATE members SET active=false,epoch=epoch+1 WHERE team=1 AND reader=7;")
    check(not sql(db, resume), "revoked reader")
    sql(db, "UPDATE members SET active=true WHERE team=1 AND reader=7;")
    check(not sql(db, resume), "readmission revived the old page")
    sql(db, "SELECT freeze(13,1,7,'sv',4);")
    check(sql(db, "SELECT * FROM page(13,1,7,'sv',5,2);") == "1|Östen", "missing new name")
    print("Swedish 1,2 then 3; German 2,3; expired and readmitted readers need fresh pages")


def denied(db, query, message):
    result = subprocess.run(db, input=query, capture_output=True, text=True, timeout=10)
    check(result.returncode and message in result.stderr, message)


def zones(db):
    sql(db, (HERE / "zones.sql").read_text())
    point = "ST_SetSRID(ST_Point(4,2),4326)"
    claim = f"SELECT assign(101,{point});"
    next_order = f"SELECT assign(102,{point});"
    sql(db, "BEGIN;" + claim + "ROLLBACK;")
    a = held(db, "order_a", claim)
    b = waiting(db, "order_b", next_order, "order_a")
    check(finish(a) == "1" and finish(b, "") == "2", "wrong stores")
    check(sql(db, claim) == "1", "lost original reservation")
    denied(db, claim.replace("(4,2)", "(5,2)"), "changed address")
    denied(db, claim.replace("101", "103"), "no eligible store")
    check(sql(db, "SELECT stock FROM stores ORDER BY id; SELECT count(*) FROM bookings;")
          == "0\n0\n9\n2", "oversold, used closed store or kept a failed order")
    print("shared edge: stores 1 then 2, retry 1, closed store untouched, no third booking")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["directory", "zones", "subscription"])
    mode = parser.parse_args().mode
    image = IMAGE
    if mode == "zones":
        image = subprocess.check_output(["docker", "build", "-q", "-"],
                                        input=(HERE / "Dockerfile").read_text(), text=True).strip()
    with postgres(image=image) as conn:
        if mode == "subscription":
            from subscription import subscription
            subscription(conn)
        else:
            {"directory": directory, "zones": zones}[mode](conn)
