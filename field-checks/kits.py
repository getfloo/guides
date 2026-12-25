"""Two counters reserve different kits with a shared camera. All items or none."""

import subprocess
import time

from db import check, postgres, sql


def session(db, name, statement):
    proc = subprocess.Popen(db, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    proc.stdin.write(f"SET application_name='{name}'; SET statement_timeout='18s';\n"
                     "SET idle_in_transaction_session_timeout='25s';\n" + statement + "\n")
    proc.stdin.flush()
    return proc


def wait_for(db, condition):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if sql(db, "SELECT EXISTS (" + condition + ");") == "t":
            return
        time.sleep(0.05)
    raise RuntimeError("expected Postgres session state not observed")


def race(db, commit):
    sql(db, "TRUNCATE loans;")
    first = session(db, "desk_a", "BEGIN; INSERT INTO loans VALUES (11,2),(11,3);")
    wait_for(db, """SELECT FROM pg_stat_activity
                    WHERE application_name='desk_a' AND state='idle in transaction'""")
    second = session(db, "desk_b", "INSERT INTO loans VALUES (12,1),(12,2);")
    wait_for(db, """SELECT FROM pg_stat_activity a, pg_stat_activity b
                    WHERE a.application_name='desk_a' AND b.application_name='desk_b'
                      AND a.pid=ANY(pg_blocking_pids(b.pid))""")
    decision = "COMMIT" if commit else "ROLLBACK"
    _, err = first.communicate(decision + ";\n", timeout=10)
    check(first.returncode == 0, err)
    _, err = second.communicate(timeout=10)
    if commit:
        check(second.returncode != 0 and "23505" in err and "one_active" in err,
              "expected the active-loan constraint to reject desk B")
    else:
        check(second.returncode == 0, err)

    rows = sql(db, "SELECT loan,item FROM loans WHERE returned_at IS NULL ORDER BY item;")
    expected = "11|2\n11|3" if commit else "12|1\n12|2"
    check(rows == expected, f"partial or duplicate allocation: {rows}")
    print(decision, "desk B waited, active loans:", rows.replace("\n", ", "))


if __name__ == "__main__":
    with postgres() as db:
        sql(db, """
            CREATE TABLE loans(loan int NOT NULL, item int NOT NULL, returned_at timestamptz,
                               PRIMARY KEY(loan,item));
            CREATE UNIQUE INDEX one_active ON loans(item) WHERE returned_at IS NULL;
        """)
        race(db, True)
        race(db, False)
