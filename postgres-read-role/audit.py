"""Local grant drift and fail-closed report delivery. No supplied credentials."""
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "field-checks"))
from db import check, postgres, sql


def login(admin, name):
    cmd = admin.copy()
    cmd[cmd.index("-U") + 1] = name
    return cmd + ["-d", "postgres"]


# psql emits a connection diagnostic before session verbosity takes effect.
DISABLED = 'role "reporter" is not permitted to log in'


def denied(cmd, statement, code="42501"):
    p = subprocess.run(cmd, input=statement, capture_output=True, text=True, timeout=10)
    check(p.returncode != 0 and code in p.stderr, f"expected denial {code}")


# Both names and statements come from a fixed server-side report registry.
QUERIES = {
    "balances": "SELECT id,cents FROM reports.balances ORDER BY id;",
    "returns": "SELECT id,cents FROM reports.returns ORDER BY id;",
}


def report(reader, recorder, request, name):
    # This fixture models one already authenticated consumer. Never accept a
    # table name or a consumer identity from the request as proof of access.
    result = []
    outcome = "unlisted"
    if name in QUERIES:
        p = subprocess.run(reader, input=QUERIES[name], capture_output=True,
                           text=True, timeout=10)
        if p.returncode == 0:
            result = p.stdout.splitlines()
            outcome = "allowed"
        elif DISABLED in p.stderr or "42501" in p.stderr:
            outcome = "denied"
        else:
            raise RuntimeError("unexpected report error")
    receipt = recorder + ["-v", f"rid={request}", "-v", f"target={name}",
                          "-v", f"outcome={outcome}", "-v", f"n={len(result)}"]
    # psql waits for the autocommit statement. On failure release no rows.
    p = subprocess.run(receipt, text=True, capture_output=True, timeout=10, input="""
      INSERT INTO events(request_id,consumer,target,outcome,rows_ready)
      VALUES (:rid,'demo',:'target',:'outcome',:n);
    """)
    if p.returncode:
        check("42501" in p.stderr, "unexpected recorder failure")
        return "audit unavailable", []
    return outcome, result


def test(admin):
    sql(admin, """
      CREATE ROLE prior_team;
      CREATE ROLE reporter LOGIN IN ROLE prior_team;
      CREATE ROLE recorder LOGIN;
      CREATE SCHEMA reports;
      CREATE TABLE reports.balances(id int PRIMARY KEY, cents int);
      CREATE TABLE reports.returns(id int PRIMARY KEY, cents int);
      CREATE TABLE reports.notes(id int PRIMARY KEY, body text);
      INSERT INTO reports.balances VALUES (1,300);
      INSERT INTO reports.returns VALUES (2,60);
      INSERT INTO reports.notes VALUES(3,'private');
      GRANT USAGE ON SCHEMA reports TO reporter;
      GRANT SELECT ON reports.balances,reports.returns TO reporter;
      GRANT SELECT(id) ON reports.notes TO prior_team;
      CREATE TABLE events(request_id int PRIMARY KEY, consumer text, target text,
                          outcome text, rows_ready int, recorded_at timestamptz DEFAULT now());
      GRANT INSERT ON events TO recorder;
    """)
    reader = login(admin, "reporter")
    recorder = login(admin, "recorder")
    drift = """SELECT has_table_privilege('reports.notes','SELECT'),
                      has_any_column_privilege('reports.notes','SELECT');"""
    check(sql(reader, drift) == "f|t", "inherited column not detected")
    check(sql(reader, "SELECT id FROM reports.notes;") == "3", "missing control")
    sql(admin, "REVOKE prior_team FROM reporter;")
    check(sql(reader, drift) == "f|f", "residual grant")
    denied(reader, "SELECT id FROM reports.notes;")
    visible = """SELECT relname FROM pg_class
      WHERE relnamespace='reports'::regnamespace AND relkind IN ('r','p','v','m','f')
        AND has_any_column_privilege(oid,'SELECT') ORDER BY relname;"""
    check(sql(reader, visible).splitlines() == sorted(QUERIES), "report scope changed")
    for name in QUERIES:
        denied(reader, f"UPDATE reports.{name} SET cents=0;")
    denied(reader, "INSERT INTO events(request_id) VALUES(99);")
    denied(recorder, "SELECT * FROM reports.balances;")
    for role in (reader, recorder):
        denied(role, "DELETE FROM events;")
    check(report(reader, recorder, 1, "balances") == ("allowed", ["1|300"]), "balances")
    check(report(reader, recorder, 2, "returns") == ("allowed", ["2|60"]), "returns")
    check(report(reader, recorder, 3, "notes") == ("unlisted", []), "unknown report")
    sql(admin, "REVOKE INSERT ON events FROM recorder;")
    check(report(reader, recorder, 4, "balances") == ("audit unavailable", []), "unlogged data")
    sql(admin, "GRANT INSERT ON events TO recorder; REVOKE SELECT ON reports.returns FROM reporter;")
    check(report(reader, recorder, 5, "returns") == ("denied", []), "removed table")
    check(report(reader, recorder, 6, "balances") == ("allowed", ["1|300"]), "remaining table")
    sql(admin, "ALTER ROLE reporter NOLOGIN;")
    denied(reader, "SELECT 1;", DISABLED)
    check(report(reader, recorder, 7, "balances") == ("denied", []), "disabled login")
    actual = sql(admin, """SELECT request_id,target,outcome,rows_ready FROM events
                        WHERE consumer='demo' AND recorded_at IS NOT NULL ORDER BY request_id;""")
    check(actual.splitlines() == ["1|balances|allowed|1", "2|returns|allowed|1",
                                  "3|notes|unlisted|0", "5|returns|denied|0",
                                  "6|balances|allowed|1", "7|balances|denied|0"], actual)
    print("column grant detected and removed; missing receipt 4 withheld its row")
    print(actual)


if __name__ == "__main__":
    with postgres() as db:
        test(db)
