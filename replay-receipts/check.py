"""Rehearse a lost response or stale review on a disposable local Postgres 17 server."""
import argparse
from decimal import Decimal
import json
import subprocess
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "field-checks"))
from db import check, postgres, sql
from kits import session, wait_for
from connector import connector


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


def wallet(db):
    sql(db, (HERE / "wallet.sql").read_text())
    request = "SELECT move(1,17,1,2,250);"
    first = held(db, "original", request)
    retry = waiting(db, "retry", request, "original")
    finish(first)  # The caller never receives the result.
    check(finish(retry, "") == "replay", "retry posted again")
    other = "SELECT move(2,17,1,2,50);"
    sql(db, "BEGIN;" + other + "ROLLBACK;")
    check(sql(db, other + """SELECT move(1,17,1,3,250);
                              SELECT move(1,17,1,2,251);""") == "posted\nconflict\nconflict",
          "changed request or other ledger misclassified")
    balances = "SELECT balance FROM wallets ORDER BY ledger,account;"
    check(sql(db, balances) == "750\n250\n0\n450\n50", "incorrect balance")
    # A balanced export can omit a whole transfer. Compare it with an
    # independent list of expected successful requests as well as both legs.
    audit = """
        WITH expected(ledger,request,account,delta) AS (
            VALUES(1,17,1,-250),(1,17,2,250),(2,17,1,-50),(2,17,2,50)
        ), absent AS (TABLE expected EXCEPT ALL TABLE extract_rows),
           extra AS (TABLE extract_rows EXCEPT ALL TABLE expected)
        SELECT (SELECT count(*) FROM absent),(SELECT count(*) FROM extra);
    """
    sql(db, "CREATE TABLE extract_rows AS TABLE journal;")
    check(sql(db, audit) == "0|0", "receipt mismatch")
    sql(db, "DELETE FROM extract_rows WHERE ledger=1;")
    check(sql(db, "SELECT sum(delta) FROM extract_rows;" + audit) == "0\n2|0",
          "missing pair went unnoticed")
    print("retry returned one receipt, changed requests refused, balanced export missing two legs")


def branch(db):
    sql(db, (HERE / "branch.sql").read_text())
    sql(db, "CREATE DATABASE rehearsal TEMPLATE postgres;")
    copy = db + ["-d", "rehearsal"]
    sql(copy, "UPDATE offers SET price=price+10;")
    plan = sql(copy, "SELECT jsonb_agg(jsonb_build_array(id,revision,price) ORDER BY id) FROM offers;")
    # Simulated sign-off pins the entire proposal before it leaves the copy.
    check(json.loads(plan) == [[1, 4, 110], [2, 7, 210]], "unexpected review data")
    sql(db, "UPDATE offers SET stock=stock-1 WHERE id=1;"
            "UPDATE offers SET price=230,revision=8 WHERE id=2;")
    run = f"SELECT apply_review(10,'{plan}');"
    failed = subprocess.run(db, input=run, text=True, capture_output=True, timeout=10)
    check(failed.returncode and "stale review" in failed.stderr, "stale proposal accepted")
    state = "SELECT id,revision,price,stock FROM offers ORDER BY id; SELECT count(*) FROM applied;"
    check(sql(db, state) == "1|4|100|9\n2|8|230|5\n0", "partial price change")
    # The reviewer explicitly approves only the first edit on a new ticket.
    approved = "SELECT apply_review(11,'[[1,4,110]]');"
    check(sql(db, approved + approved + "SELECT apply_review(11,'[[1,4,115]]');")
          == "applied\nreplay\nconflict", "ticket reused")
    check(sql(db, state) == "1|5|110|9\n2|8|230|5\n1", "overwrote sale or repricing")
    print("stale batch rolled back, reviewed price 110, live stock 9, newer price 230")
    # Full-month small service. Model fully awake hours at the CPU floor.
    rate = Decimal("0.25")*Decimal("0.045") + Decimal("0.5")*Decimal("0.015")
    base, minimum = Decimal("2.80"), Decimal("3")
    for hours, expected in [(2, "0"), (24, "0.25")]:
        added = max(minimum, base + hours*rate) - max(minimum, base)
        check(added == Decimal(expected), "incorrect service minimum")
        print(f"{hours} awake hours: {rate*hours:.4f} credits, +{added:.2f} above baseline")


if __name__ == "__main__":
    modes = {"wallet": wallet, "connector": connector, "branch": branch}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=modes)
    choice = parser.parse_args().mode
    with postgres(logical=choice == "connector") as conn:
        modes[choice](conn)
