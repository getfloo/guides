"""Test one report. Inputs, user IDs and provider receipts are synthetic."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'field-checks'))
from db import check, postgres, sql
from kits import session, wait_for

PG19 = 'postgres@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8'
FIRST = "SELECT * FROM queue_notice(1,1,'Lee');"
NEXT = "SELECT * FROM queue_notice(2,2,'Lee');"
CORRECT = "UPDATE sharing SET current_rev=2,generation=generation+1 WHERE report=7;"
APPROVE = "INSERT INTO approvals SELECT revision,digest,'Max' FROM batches WHERE revision=2;"


def read(db, delivery, person='Lee'):
    return sql(db + ['-v', 'ref=' + delivery, '-v', 'actor=' + person],
               "SELECT convert_from(csv,'UTF8') FROM download(:'ref',:'actor') AS csv;")


def race(db, change, stale):
    first = session(db, 'publisher', 'BEGIN; ' + change)
    wait_for(db, """SELECT FROM pg_stat_activity WHERE application_name='publisher'
                    AND state='idle in transaction'""")
    second = session(db, 'retry', stale)
    wait_for(db, """SELECT FROM pg_stat_activity a, pg_stat_activity b
                    WHERE a.application_name='publisher' AND b.application_name='retry'
                      AND a.pid=ANY(pg_blocking_pids(b.pid))""")
    _, err = first.communicate("COMMIT;\n", timeout=12)
    check(first.returncode == 0, err)
    result, err = second.communicate(timeout=12)
    check(second.returncode == 0 and not result.strip(), err or 'stale dispatch')


def correction(db):
    race(db, CORRECT, FIRST)
    check(not sql(db, NEXT), 'approval copied to new bytes')
    check(sql(db, 'SELECT count(DISTINCT digest) FROM batches;') == '2', 'same CSV')
    check(sql(db, 'SELECT count(*) FROM deliveries;') == '0', 'queued too early')
    sql(db, APPROVE)
    new = sql(db, NEXT)
    check(read(db, new) == 'wire,cents\na,450\nb,550', 'wrong export')
    check(not read(db, new, 'Pat'), 'unassigned reader')
    check(not sql(db, NEXT), 'duplicate notice')
    print('Same 1000 cents. Old worker waited. New bytes required fresh approval.')


def receipt(db):
    race(db, "UPDATE sharing SET recipient=NULL WHERE report=7;", FIRST)
    sql(db, "UPDATE sharing SET recipient='Lee',generation=2 WHERE report=7;")
    check(not sql(db, FIRST), 'old job used the new invitation')
    old = sql(db, "SELECT * FROM queue_notice(1,2,'Lee');")
    check(read(db, old) == 'wire,cents\na,400\nb,600', 'missing initial export')
    # Provider accepts the link notice, but the worker times out. Keep its evidence.
    digest = sql(db, "SELECT encode(digest,'hex') FROM batches WHERE revision=1;")
    proof = (old, 'Lee', digest, 'accepted-1')
    sql(db, "UPDATE sharing SET recipient=NULL WHERE report=7;")
    check(not read(db, old), 'revoked download')
    sql(db, "UPDATE sharing SET recipient='Lee',generation=3 WHERE report=7;")
    check(not read(db, old), 'reinvitation revived the old link')
    sql(db, CORRECT + APPROVE)
    new = sql(db, "SELECT * FROM queue_notice(2,4,'Lee');")
    check(new and new != old, 'missing replacement')
    check(sql(db, "SELECT count(*) FROM deliveries;") == '2', "unexpected dispatch")

    # Reconcile verified provider metadata only. No access to CSV bytes is needed.
    def record(ref, actor, fingerprint, receipt):
        cmd = db + ['-v', 'ref=' + ref, '-v', 'actor=' + actor,
                    '-v', 'digest=' + fingerprint, '-v', 'receipt=' + receipt]
        return sql(cmd,
                   """UPDATE deliveries SET receipt=:'receipt' WHERE id=:'ref'
                      AND recipient=:'actor' AND digest=decode(:'digest','hex')
                      AND receipt IS NULL RETURNING id;""")

    check(not record(new, *proof[1:]), 'wrong CSV credited')
    check(not record(old, 'Pat', *proof[2:]), 'wrong contact credited')
    check(record(*proof) == old and not record(*proof), 'receipt replay')
    check(sql(db, "SELECT revision,coalesce(receipt,'pending') FROM deliveries ORDER BY revision;")
          == '1|accepted-1\n2|pending', 'receipt closed another delivery')
    check(not read(db, old) and read(db, new).endswith('b,550'), 'incorrect download')
    print('Old link denied after re-invite. Late receipt closed only revision 1. Revision 2 pending.')


if __name__ == '__main__':
    cases = {'correction': correction, 'receipt': receipt}
    if len(sys.argv) != 2 or sys.argv[1] not in cases:
        raise SystemExit('Choose correction or receipt')
    with postgres(image=PG19) as conn:
        check(sql(conn, "SHOW server_version_num;") == '190000', 'expected 19.0')
        sql(conn, (HERE / 'release.sql').read_text())
        cases[sys.argv[1]](conn)
