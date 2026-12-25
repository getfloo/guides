"""Block a real Postgres transaction, then change the facts it depends on."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "field-checks"))
from db import check, postgres, sql
from kits import session, wait_for


def blocked(db, hold, action, expected):
    first = session(db, "holder", "BEGIN; " + hold)
    wait_for(db, """SELECT FROM pg_stat_activity WHERE application_name='holder'
                    AND state='idle in transaction'""")
    second = session(db, "app", action)
    wait_for(db, """SELECT FROM pg_stat_activity h, pg_stat_activity a
                    WHERE h.application_name='holder' AND a.application_name='app'
                    AND h.pid=ANY(pg_blocking_pids(a.pid))""")
    _, err = first.communicate("COMMIT;\n", timeout=10)
    check(first.returncode == 0, err)
    out, err = second.communicate(timeout=10)
    check(second.returncode == 0 and out.strip() == expected, (out, err))


# Acquire the locks in one statement. At READ COMMITTED the next statement
# sees votes committed during that wait. Lock the grant until commit too.
MERGE_BODY = """
DO $$
BEGIN
  PERFORM 1 FROM grants WHERE actor=5 AND allowed FOR SHARE;
  IF NOT FOUND THEN RETURN; END IF;
  PERFORM id FROM ideas WHERE id IN (1,2) ORDER BY id FOR UPDATE;
  IF (SELECT count(*) FROM ideas WHERE id IN (1,2) AND target IS NULL) <> 2
  THEN RETURN; END IF;
  INSERT INTO votes SELECT 1,voter FROM votes WHERE idea=2 ON CONFLICT DO NOTHING;
  DELETE FROM votes WHERE idea=2;
  UPDATE ideas SET target=1 WHERE id=2;
  INSERT INTO merges VALUES(5,2,1);
END $$;
"""
MERGE = "BEGIN ISOLATION LEVEL READ COMMITTED;" + MERGE_BODY + "COMMIT;"
VOTE = """INSERT INTO votes SELECT id,9 FROM ideas
          WHERE id=2 AND target IS NULL FOR SHARE
          ON CONFLICT DO NOTHING RETURNING voter;"""


def votes(db):
    sql(db, """
    CREATE TABLE ideas(id int PRIMARY KEY, target int REFERENCES ideas);
    CREATE TABLE votes(idea int REFERENCES ideas,voter int,PRIMARY KEY(idea,voter));
    CREATE TABLE merges(actor int, source int PRIMARY KEY, target int);
    INSERT INTO ideas VALUES(1,NULL),(2,NULL);
    INSERT INTO votes VALUES(1,7),(2,7),(2,8);
    """)
    blocked(db, "UPDATE grants SET allowed=false WHERE actor=5;", MERGE, "")
    check(sql(db, "SELECT count(*) FROM merges; SELECT count(*) FROM votes;") == "0\n3",
          "revoked moderator changed votes")
    sql(db, "UPDATE grants SET allowed=true WHERE actor=5;")
    blocked(db, VOTE, MERGE, "")
    # A stale client tries the old idea after the merge. The moderator retries too.
    check(sql(db, VOTE + MERGE) == "", "stale vote accepted")
    result = sql(db, """SELECT idea,voter FROM votes ORDER BY idea,voter;
                        SELECT actor,source,target FROM merges;""")
    check(result == "1|7\n1|8\n1|9\n5|2|1", result)
    print("votes: revoked merge denied, voters 7/8/9 retained once, stale vote denied")

    # Reverse the lock order between requests. The in-flight voter must recheck.
    sql(db, """TRUNCATE votes, merges; UPDATE ideas SET target=NULL;
               INSERT INTO votes VALUES(2,7);""")
    blocked(db, MERGE_BODY, VOTE, "")
    check(sql(db, "SELECT idea,voter FROM votes;") == "1|7", "late vote survived")
    print("votes: waiting voter observed redirect and wrote nothing")


PUBLISH = """
BEGIN;
WITH authorised AS (
    SELECT actor FROM grants WHERE actor=5 AND allowed FOR SHARE
), reviewed AS (
    SELECT issue,rev FROM revisions WHERE issue=7 AND rev=2 AND approved FOR SHARE
), moved AS (
    UPDATE live l SET rev=r.rev FROM authorised a, reviewed r
    WHERE l.issue=r.issue AND l.rev=1 RETURNING l.issue,l.rev,a.actor
), queued AS (
    INSERT INTO outbox SELECT issue,rev FROM moved RETURNING issue,rev
)
INSERT INTO audit SELECT m.* FROM moved m JOIN queued USING(issue,rev)
RETURNING rev;
COMMIT;
"""


def publish(db):
    sql(db, """
    CREATE TABLE revisions(issue int,rev int,approved boolean,PRIMARY KEY(issue,rev));
    CREATE TABLE live(issue int PRIMARY KEY,rev int,
                      FOREIGN KEY(issue,rev) REFERENCES revisions);
    CREATE TABLE outbox(issue int,rev int,PRIMARY KEY(issue,rev));
    CREATE TABLE audit(issue int,rev int,actor int,PRIMARY KEY(issue,rev));
    INSERT INTO revisions VALUES(7,1,true),(7,2,true),(7,3,false);
    INSERT INTO live VALUES(7,1);
    """)
    state = """SELECT rev FROM live; SELECT count(*) FROM outbox; SELECT count(*) FROM audit;"""
    for change in ("UPDATE grants SET allowed=false WHERE actor=5;",
                   "UPDATE revisions SET approved=false WHERE issue=7 AND rev=2;"):
        blocked(db, change, PUBLISH, "")
        check(sql(db, state) == "1\n0\n0", "revoked publication became visible")
        sql(db, """UPDATE grants SET allowed=true WHERE actor=5;
                   UPDATE revisions SET approved=true WHERE issue=7 AND rev=2;""")
    # Simulate an audit sink rejecting the write after advancing the pointer.
    sql(db, "ALTER TABLE audit ADD CONSTRAINT inject_failure CHECK (false);")
    p = session(db, "fault", PUBLISH)
    _, err = p.communicate(timeout=10)
    check(p.returncode != 0 and "23514" in err and "inject_failure" in err, err)
    check(sql(db, state) == "1\n0\n0", "failed audit leaked publication")
    sql(db, "ALTER TABLE audit DROP CONSTRAINT inject_failure;")
    check(sql(db, PUBLISH + PUBLISH) == "2", "expected one transition")
    check(sql(db, state) == "2\n1\n1", "wrong publication state")
    check(sql(db, "SELECT * FROM outbox; SELECT * FROM audit;") == "7|2\n7|2|5",
          "wrong revision or actor")
    print("publish: revoked role/review denied, audit fault rolled back, one event for revision 2")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["votes", "publish"])
    args = parser.parse_args()
    with postgres() as db:
        sql(db, """CREATE TABLE grants(actor int PRIMARY KEY,allowed boolean NOT NULL);
                   INSERT INTO grants VALUES(5,true);""")
        {"votes": votes, "publish": publish}[args.case](db)
