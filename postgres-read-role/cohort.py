"""Compare the actual CSV bytes read by a limited login before and after edits."""
from pathlib import Path
import hashlib
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'field-checks'))
from db import check, postgres, sql

PG19 = 'postgres@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8'
COPY = """COPY (SELECT line,orders,email FROM reports.batch7 ORDER BY line)
          TO STDOUT WITH (FORMAT csv, HEADER, ENCODING 'UTF8');"""


def query(db, role, statement, denied=False):
    cmd = db.copy()
    cmd[cmd.index('-U') + 1] = role
    # Keep the database fixed when switching logins. Preserve even the final LF.
    r = subprocess.run(cmd + ['-d', 'postgres'], input=statement.encode(),
                       capture_output=True, timeout=15)
    if denied:
        check(r.returncode != 0 and b'42501' in r.stderr and not r.stdout, r.stderr)
    else:
        check(r.returncode == 0, r.stderr)
    return r.stdout


def run(db):
    check(sql(db, 'SHOW server_version_num;') == '190000', 'expected 19.0')
    sql(db, """
        CREATE ROLE analyst LOGIN;
        CREATE ROLE support LOGIN;
        CREATE TABLE contacts (id int PRIMARY KEY, email text, orders int, joined date);
        INSERT INTO contacts VALUES (8,'b@example.invalid',1,'2026-01-02'),
                                    (4,'a@example.invalid',2,'2026-01-01');
        CREATE SCHEMA reports;
        BEGIN;
        CREATE TABLE reports.batch7 AS
            SELECT row_number() OVER (ORDER BY id) AS line, orders, '[masked]'::text AS email
            FROM contacts WHERE joined >= DATE '2026-01-01' AND joined < DATE '2026-02-01';
        GRANT USAGE ON SCHEMA reports TO analyst;
        GRANT SELECT ON reports.batch7 TO analyst;
        GRANT SELECT (id,email) ON contacts TO support;
        COMMIT;
    """)
    before = query(db, 'analyst', COPY)
    check(before == b'line,orders,email\n1,2,[masked]\n2,1,[masked]\n', before)
    sql(db, """UPDATE contacts SET email='edited@example.invalid', orders=9 WHERE id=4;
               INSERT INTO contacts VALUES (1,'late@example.invalid',7,'2026-01-04');""")
    check(query(db, 'support', 'SELECT email FROM contacts WHERE id=4;') ==
          b'edited@example.invalid\n', 'support missed correction')
    check(query(db, 'analyst', COPY) == before, 'export drift')
    print('Batch 7 unchanged after correction and late arrival.', hashlib.sha256(before).hexdigest())
    query(db, 'support', 'SELECT orders FROM contacts;', denied=True)
    query(db, 'analyst', 'SELECT email FROM contacts;', denied=True)
    query(db, 'analyst', 'UPDATE reports.batch7 SET orders=0;', denied=True)
    sql(db, 'REVOKE SELECT ON reports.batch7 FROM analyst;')
    query(db, 'analyst', COPY, denied=True)
    print('Support read the corrected email. Four permission checks returned 42501.')


if __name__ == '__main__':
    with postgres(image=PG19) as conn:
        run(conn)
