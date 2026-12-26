"""Exercise a single shop's private shortage queue on isolated local Postgres."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "field-checks"))
from db import check, postgres, sql
from kits import session, wait_for


def expect(db, statement, result):
    actual = sql(db, statement)
    check(actual == result, f"{statement}: expected {result!r}, got {actual!r}")


def finish(process, command):
    out, err = process.communicate(command + "\n", timeout=15)
    check(process.returncode == 0, err)
    return out.strip()


def race(db, commit):
    sql(db, "UPDATE picks SET owner=NULL WHERE site='east';")
    first = session(db, "picker_a", """
        BEGIN ISOLATION LEVEL READ COMMITTED;
        SELECT take_pick('alex','east',42,1);
    """)
    wait_for(db, """SELECT FROM pg_stat_activity WHERE application_name='picker_a'
                    AND state='idle in transaction'""")
    second = session(db, "picker_b", """
        BEGIN ISOLATION LEVEL READ COMMITTED;
        SELECT take_pick('bea','east',42,1);
    """)
    wait_for(db, """SELECT FROM pg_stat_activity a, pg_stat_activity b
                    WHERE a.application_name='picker_a' AND b.application_name='picker_b'
                      AND a.pid = ANY(pg_blocking_pids(b.pid))""")
    decision = "COMMIT" if commit else "ROLLBACK"
    check(finish(first, decision + ";") == "claimed", "first claim failed")
    result = finish(second, "COMMIT;")
    check(result == ("taken" if commit else "claimed"), "second claim: " + result)
    winner = "alex" if commit else "bea"
    expect(db, "SELECT * FROM desk('alex');", "east|42|1|2|" + winner)
    print(decision, "second picker waited, owner", winner)


def restock_while_waiting(db):
    sync = session(db, "restock", """
        BEGIN;
        SELECT sync_pick('east',42,3,6,6);
    """)
    wait_for(db, """SELECT FROM pg_stat_activity WHERE application_name='restock'
                    AND state='idle in transaction'""")
    retry = session(db, "retry", """
        BEGIN ISOLATION LEVEL READ COMMITTED;
        SELECT take_pick('alex','east',42,1);
    """)
    wait_for(db, """SELECT FROM pg_stat_activity a, pg_stat_activity b
                    WHERE a.application_name='restock' AND b.application_name='retry'
                      AND a.pid = ANY(pg_blocking_pids(b.pid))""")
    check(finish(sync, "COMMIT;") == "t", "restock failed")
    check(finish(retry, "COMMIT;") == "refresh", "stale retry succeeded")
    print("Restock committed while the old claim waited. Refresh required.")


def run(db):
    sql(db, (HERE / "desk.sql").read_text())
    expect(db, "SELECT * FROM desk('alex');", "east|42|1|2|")
    expect(db, "SELECT * FROM desk('cam');", "west|43|1|4|")
    expect(db, "SELECT * FROM desk('unknown');", "")
    expect(db, "SELECT take_pick('cam','east',42,1);", "denied")
    print("Location checks passed. Order 42 needs 6, can pick 4, short 2.")
    race(db, False)
    race(db, True)

    # A claim assigns a person. Even a retry must leave quantities alone.
    expect(db, "SELECT take_pick('alex','east',42,1);", "already yours")
    expect(db, "SELECT needed,allocatable FROM picks WHERE site='east';", "6|4")
    sql(db, "DELETE FROM staff WHERE actor='bea';")
    expect(db, "SELECT * FROM desk('bea');", "")
    expect(db, "SELECT take_pick('bea','east',42,1);", "denied")

    # A scheduled read catches a missed restock. Neither a delayed snapshot
    # nor an old browser tab can reassign the closed task.
    restock_while_waiting(db)
    expect(db, "SELECT sync_pick('east',42,2,6,4);", "f")
    expect(db, "SELECT sync_pick('east',42,3,6,6);", "f")
    expect(db, "SELECT take_pick('alex','east',42,3);", "refresh")
    expect(db, "SELECT * FROM desk('alex');", "")
    expect(db, "SELECT version,allocatable,owner IS NULL FROM picks WHERE site='east';",
           "3|6|t")
    expect(db, "SELECT sync_pick('east',42,4,6,5);", "t")
    expect(db, "SELECT take_pick('alex','east',42,1);", "refresh")
    expect(db, "SELECT * FROM desk('alex');", "east|42|4|1|")
    expect(db, "SELECT * FROM desk('cam');", "west|43|1|4|")
    print("PASS: retry kept stock unchanged, restock closed the task, new shortage unclaimed")


if __name__ == "__main__":
    with postgres() as db:
        print(sql(db, "SHOW server_version;"))
        run(db)
