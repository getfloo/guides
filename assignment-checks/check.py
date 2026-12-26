"""Run isolated Postgres checks on synthetic assignments and print jobs."""
import argparse
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "field-checks"))
from db import check, postgres, sql
from kits import session, wait_for

IMAGE = "postgres@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8"


def denied(db, statement, code):
    result = subprocess.run(db, input=statement, capture_output=True, text=True, timeout=20)
    check(result.returncode != 0 and code in result.stderr, f"expected {code}: {result.stderr}")


def handoff(db):
    sql(db, (HERE / "handoff.sql").read_text())
    first = "SELECT postpone(412,'move',7,'2027-04-01','2027-04-08');"
    rival = "SELECT postpone(412,'other',7,'2027-04-01','2027-04-15');"
    owners = """SELECT string_agg(staff::text,',' ORDER BY day) FROM assignments
        CROSS JOIN (VALUES (DATE '2027-03-31'),(DATE '2027-04-01'),(DATE '2027-04-07'),
                           (DATE '2027-04-08'),(DATE '2027-04-30'),(DATE '2027-05-01')) AS d(day)
        WHERE ext=412 AND span @> day;"""
    sql(db, "BEGIN; " + first)  # connection closes before COMMIT
    check(sql(db, owners) == "1,2,2,2,2,3", "aborted handoff changed ownership")
    check(sql(db, "SELECT count(*) FROM changes;") == "0", "aborted receipt survived")
    a = session(db, "editor_a", "BEGIN; " + first)
    wait_for(db, "SELECT FROM pg_stat_activity WHERE application_name='editor_a' AND state='idle in transaction'")
    b = session(db, "editor_b", rival)
    wait_for(db, """SELECT FROM pg_stat_activity a, pg_stat_activity b
        WHERE a.application_name='editor_a' AND b.application_name='editor_b'
          AND a.pid=ANY(pg_blocking_pids(b.pid))""")
    check(sql(db, owners) == "1,2,2,2,2,3", "uncommitted schedule visible")
    out, err = a.communicate("COMMIT;\n", timeout=10)
    check(a.returncode == 0 and out.strip() == "8", err)
    _, err = b.communicate(timeout=10)
    check(b.returncode != 0 and "P4002" in err, "stale editor did not get a version conflict")
    check(sql(db, first) == "8", "lost response produced a second change")
    denied(db, first.replace("04-08", "04-09"), "P4001")
    denied(db, "SELECT postpone(412,'late',8,'2027-04-08','2027-05-01');", "P4003")
    denied(db, "INSERT INTO assignments VALUES (412,4,'[2027-04-07,2027-04-09)');", "23P01")
    check(sql(db, owners) == "1,1,1,2,2,3", "wrong owners across the handoff")
    check(sql(db, "SELECT revision,(SELECT count(*) FROM changes) FROM phones;") == "8|1",
          "retry or conflict changed schedule")
    print("412: April 7 staff 1, April 8 staff 2, May 1 staff 3. Revision 8, one receipt.")


def printer(db):
    sql(db, (HERE / "print.sql").read_text())
    # A separate database stands in for a spooler. Duplicate requests would create extra rows.
    sql(db, "CREATE DATABASE spool;")
    spool = db + ["-d", "spool"]
    sql(spool, "CREATE TABLE received(token text, device text, document text);")
    claim = "SELECT * FROM claim();"
    check(sql(db, claim) == "1|1", "first claim failed")
    sql(db, "UPDATE jobs SET lease_until=clock_timestamp() WHERE id=1;")
    check(sql(db, claim) == "1|2", "unsent claim did not recover")
    prepare = "SELECT token,device,document FROM prepare_send(1,2,'req-1');"
    check(not sql(db, prepare.replace("1,2,", "1,1,")), "expired worker got permission to send")
    payload = sql(db, prepare)
    check(payload == "req-1|north|label-a-v3", "wrong envelope")
    # The spooler accepts the request but the sender loses the reply.
    sql(spool, "COPY received FROM STDIN WITH (DELIMITER '|');\n" + payload + "\n\\.\n")
    sql(db, "UPDATE jobs SET lease_until=clock_timestamp() WHERE id=1;")
    check(sql(db, claim) == "2|1", "uncertain request was requeued")
    check(not sql(db, prepare), "duplicate send permitted")
    # The second worker stops after committing its intent, before sending anything.
    sql(db, "SELECT * FROM prepare_send(2,1,'req-2');")
    sql(db, "UPDATE jobs SET lease_until=clock_timestamp() WHERE id=2;")
    check(not sql(db, claim), "missing response triggered another send")
    check(not sql(spool, "SELECT token FROM received WHERE token='req-2';"), "unexpected second receipt")

    confirm = "SELECT * FROM confirm(1,2,'req-1','north','label-a-v3');"
    for mismatch in [("1,2,", "1,1,"), ("req-1", "req-2"), ("north", "south"), ("v3", "v2")]:
        check(not sql(db, confirm.replace(*mismatch)), "mismatched receipt accepted")
    check(sql(spool, "SELECT * FROM received WHERE token='req-1';") == payload,
          "expected one matching spooler record")
    check(sql(db, confirm) == "1" and not sql(db, confirm), "receipt replay changed state")
    check(sql(db, "SELECT id,state FROM jobs ORDER BY id;") == "1|accepted\n2|uncertain",
          "expected one accepted, one unresolved")
    check(sql(spool, "SELECT count(*) FROM received;") == "1", "duplicate request")
    print("Spooler accepted 1 once. Job 2 held for review. Physical output unknown.")


def blocked(db, holder, waiting, error=None):
    a = session(db, "holder", "BEGIN; " + holder)
    wait_for(db, "SELECT FROM pg_stat_activity WHERE application_name='holder' AND state='idle in transaction'")
    b = session(db, "waiting", waiting)
    wait_for(db, """SELECT FROM pg_stat_activity a, pg_stat_activity b
        WHERE a.application_name='holder' AND b.application_name='waiting'
          AND a.pid=ANY(pg_blocking_pids(b.pid))""")
    _, err = a.communicate("COMMIT;\n", timeout=10)
    check(a.returncode == 0, err)
    out, err = b.communicate(timeout=10)
    if error:
        check(b.returncode != 0 and error in err, f"expected {error}: {out} {err}")
    else:
        check(b.returncode == 0, err)
    return out.strip()


def roster(db):
    sql(db, (HERE / "roster.sql").read_text())
    first = "SELECT approve(71,1,1,30);"
    second = "SELECT approve(72,2,1,30);"
    denied(db, "SELECT approve(73,1,1,30);", "42501")
    blocked(db, "DELETE FROM managers WHERE person=72;", second, "42501")
    check(sql(db, "SELECT count(*) FROM decisions;") == "0", "unauthorized approval")
    sql(db, "INSERT INTO managers VALUES(72,1);")
    blocked(db, first, second, "23P01")
    denied(db, first, "P4002")
    check(sql(db, "SELECT approve(72,3,1,30);") == "2", "adjacent shift rejected")
    check(sql(db, "SELECT id,worker,revision FROM shifts ORDER BY id;") ==
          "1|30|2\n2|20|1\n3|30|2", "overlap or lost assignment")
    check(sql(db, "SELECT * FROM decisions ORDER BY shift;") ==
          "1|2|71|30\n3|2|72|30", "unexpected decision")
    print("30 workers: revoked manager denied, overlap rejected, adjacent shift approved, two decisions")


def seats(db):
    sql(db, (HERE / "seats.sql").read_text())
    late = "SELECT settle('payment-a',8,10,'old');"
    valid = "SELECT settle('payment-b',8,20,'new');"
    change = """UPDATE seats SET buyer=20,token='new',held_at=clock_timestamp()
                WHERE id=8 AND token='old' AND paid_by IS NULL
                AND held_at+interval '5 minutes'<=clock_timestamp();"""
    check(blocked(db, change, late) == "review", "late buyer received seat")
    sql(db, "BEGIN; " + valid)  # lost connection rolls back both receipt and seat
    check(sql(db, "SELECT paid_by IS NULL,(SELECT count(*) FROM receipts) FROM seats;")
          == "t|1", "partial settlement")
    check(blocked(db, valid, valid) == "issue", "retry lost the successful outcome")
    check(sql(db, late) == "review", "late decision changed")
    denied(db, valid.replace("payment-b", "payment-a"), "P4001")
    check(sql(db, "SELECT buyer,paid_by FROM seats;") == "20|payment-b", "wrong buyer")
    check(sql(db, "SELECT payment,outcome FROM receipts ORDER BY payment;")
          == "payment-a|review\npayment-b|issue", "wrong receipts")
    print("Seat 8: late payment held for review, two deliveries of payment-b issued one seat to buyer 20")


if __name__ == "__main__":
    cases = {"handoff": handoff, "printer": printer, "roster": roster, "seats": seats}
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=cases)
    case = parser.parse_args().case
    with postgres(image=IMAGE) as connection:
        version = sql(connection, "SELECT version();")
        check(sql(connection, "SHOW server_version_num;") == "190000", version)
        print(version)
        cases[case](connection)
