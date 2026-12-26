"""Rehearse a private supplier checklist. No file, identity or email services."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "field-checks"))
from db import postgres, sql, check
from kits import session, wait_for

PG19 = "postgres@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8"


def race(db, first, second):
    a = session(db, 'first', 'BEGIN; ' + first)
    wait_for(db, "SELECT FROM pg_stat_activity WHERE application_name='first' AND state='idle in transaction'")
    b = session(db, 'second', second)
    wait_for(db, """SELECT FROM pg_stat_activity a, pg_stat_activity b
        WHERE a.application_name='first' AND b.application_name='second'
          AND a.pid=ANY(pg_blocking_pids(b.pid))""")
    left, error = a.communicate("COMMIT;\n", timeout=12)
    check(a.returncode == 0, error)
    right, error = b.communicate(timeout=12)
    check(b.returncode == 0, error)
    return left.strip(), right.strip()


def run(db):
    print(sql(db, 'SELECT version();'))
    check(sql(db, "SHOW server_version_num;") == '190000', "expected 19.0")
    sql(db, (HERE / 'portal.sql').read_text())
    reminder = "SELECT * FROM enqueue('2027-05-01');"
    eligible = "SELECT revision,contact FROM eligible;"
    check(not sql(db, "SELECT * FROM enqueue('2027-04-30');"), "early reminder")
    check(race(db, reminder, reminder) == ('A', ''), "duplicate notice")
    check(sql(db, eligible) == '0|Ada', 'wrong contact')
    remove = "DELETE FROM access_list WHERE vendor='A' AND actor='Ada';"
    check(race(db, remove, "SELECT publish('Ada','A',0,11);") == ('', 'f'), 'revoked upload')
    check(not sql(db, eligible), 'revoked contact')
    sql(db, "UPDATE checklist SET contact='Lee';")
    check(sql(db, eligible) == '0|Lee', 'failed to resolve current contact')
    for args in ("'Bea','A',0,13", "'Lee','A',0,11", "'Lee','A',0,12", "'Lee','A',0,15"):
        check(sql(db, f"SELECT publish({args});") == 'f', 'unverified upload')
    check(sql(db, "SELECT publish('Lee','A',0,13);") == 't', 'valid upload failed')
    check(not sql(db, eligible), 'reminder for submitted certificate')
    for actor, expected in [('Ada', ''), ('Bea', ''), ('Max', '13'), ('Lee', '13')]:
        check(sql(db, f"SELECT * FROM readable('{actor}','A');") == expected, 'wrong reader')
    print('Revoked, foreign and incomplete uploads stayed private. Revision 1 published.')
    stale = "SELECT decide('Max','A',1,sha256('first'),'approved');"
    replace = "SELECT publish('Lee','A',1,14);"
    check(race(db, replace, stale) == ('t', 'f'), 'reviewer approved superseded file')
    reject = "SELECT decide('Max','A',2,sha256('second'),'rejected');"
    # An old revision must fail even if its supplied digest matches the current file.
    check(sql(db, reject.replace("'A',2", "'A',1")) == 'f', 'wrong revision accepted')
    for wrong in (reject.replace('Max','Lee'), reject.replace('second','first')):
        check(sql(db, wrong) == 'f', 'wrong reviewer or digest')
    check(sql(db, reject) == 't' and sql(db, reject) == 'f', 'decision replay')
    check(sql(db, 'SELECT revision,reviewer,outcome FROM decisions;') == '2|Max|rejected',
          'wrong decision history')
    print('Stale approval denied. One rejection for revision 2.')
    check(race(db, reminder, reminder) == ('A', ''), 'missing replacement notice')
    check(sql(db, eligible) == '2|Lee', 'old revision escaped')
    sql(db, "UPDATE checklist SET due='2027-05-08';")
    check(not sql(db, eligible) and not sql(db, reminder), 'old deadline escaped')
    check(sql(db, 'SELECT count(*) FROM notices;') == '2', 'unexpected queue size')
    print('Two concurrent producers queued one notice per revision. No stale notice eligible.')


if __name__ == '__main__':
    with postgres(image=PG19) as conn:
        run(conn)
