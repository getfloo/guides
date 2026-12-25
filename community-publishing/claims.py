"""Postgres READ COMMITTED races. No hosted database or application accounts."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "field-checks"))
from db import check, postgres, sql
from kits import session, wait_for


def race(db, hold, retry, commit, between=None):
    owner = session(db, "owner", "BEGIN ISOLATION LEVEL READ COMMITTED; " + hold)
    wait_for(db, """SELECT FROM pg_stat_activity WHERE application_name='owner'
                    AND state='idle in transaction'""")
    if between:
        sql(db, between)
    other = session(db, "retry", "BEGIN ISOLATION LEVEL READ COMMITTED; " + retry + " COMMIT;")
    wait_for(db, """SELECT FROM pg_stat_activity h, pg_stat_activity a
                    WHERE h.application_name='owner' AND a.application_name='retry'
                    AND h.pid=ANY(pg_blocking_pids(a.pid))""")
    _, err = owner.communicate("COMMIT;\n" if commit else "ROLLBACK;\n", timeout=10)
    check(owner.returncode == 0, err)
    result, err = other.communicate(timeout=10)
    check(other.returncode == 0, err)
    return result.strip()


def referrals(db):
    sql(db, """
    CREATE TABLE members(member int PRIMARY KEY, verified boolean NOT NULL,
                         inviter int REFERENCES members, CHECK (inviter<>member));
    INSERT INTO members VALUES(1,true,NULL),(2,true,NULL);
    """)
    first = "INSERT INTO members VALUES(3,false,1) ON CONFLICT(member) DO NOTHING;"
    retry = """
    WITH added AS (
      INSERT INTO members VALUES(3,false,2) ON CONFLICT(member) DO NOTHING RETURNING inviter
    )
    SELECT inviter FROM added UNION ALL SELECT inviter FROM members WHERE member=3;
    SELECT 'stored',inviter FROM members WHERE member=3;
    """
    # A same-statement fallback can miss the other transaction's winning insert.
    for commit in (True, False):
        sql(db, "DELETE FROM members WHERE member=3;")
        receipt = race(db, first, retry, commit)
        expected = "stored|1" if commit else "2\nstored|2"
        check(receipt == expected, receipt)
        winner = 1 if commit else 2
        confirm = "UPDATE members SET verified=true WHERE member=3 AND NOT verified RETURNING inviter;"
        check(sql(db, confirm + confirm) == str(winner), "duplicate confirmation")
        check(sql(db, first + "SELECT inviter FROM members WHERE member=3;") == str(winner),
              "late request reassigned the signup")
        print(f"first commit={commit}, credited inviter {winner} once")


# Only the transaction creating the header can capture responses. A new
# statement reads the winning header, including when its batch has no rows.
FREEZE = """
WITH won AS (
  INSERT INTO exports VALUES (7,41) ON CONFLICT DO NOTHING RETURNING survey,request
)
INSERT INTO frozen
SELECT w.survey,w.request,r.id,r.rev,r.score
FROM won w JOIN responses r USING(survey);
"""
READ = """
SELECT e.request,count(f.id),coalesce(max(f.rev)::text,'none'),coalesce(max(f.score)::text,'missing')
FROM exports e LEFT JOIN frozen f USING(survey,request)
WHERE e.survey=7 AND e.request=41 GROUP BY e.request;
"""


def survey(db):
    sql(db, """
    CREATE TABLE exports(survey int,request int,PRIMARY KEY(survey,request));
    CREATE TABLE responses(survey int,id int,rev int,score int,PRIMARY KEY(survey,id));
    CREATE TABLE frozen(survey int,request int,id int,rev int,score int,
                        PRIMARY KEY(survey,request,id),
                        FOREIGN KEY(survey,request) REFERENCES exports);
    """)
    for partial, commit, expected in [(False, True, "41|0|none|missing"),
                                      (True, True, "41|1|1|missing"),
                                      (True, False, "41|1|2|0")]:
        sql(db, """TRUNCATE exports,responses,frozen;
                   INSERT INTO exports VALUES (8,41);
                   INSERT INTO responses VALUES (8,9,1,99);""")
        if partial:
            sql(db, "INSERT INTO responses VALUES (7,9,1,NULL);")
        # Finish after the owner's copy but before the duplicate claim.
        finish = """
          INSERT INTO responses VALUES (7,9,2,0)
          ON CONFLICT(survey,id) DO UPDATE SET rev=2,score=0;
        """
        result = race(db, FREEZE, FREEZE + READ, commit, between=finish)
        check(result == expected, (result, expected))
        check(sql(db, FREEZE + READ) == expected, "replay changed the export")
        print(f"partial={partial} first commit={commit} batch|rows|revision|score: {result}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["referrals", "survey"])
    args = parser.parse_args()
    with postgres() as db:
        {"referrals": referrals, "survey": survey}[args.case](db)
