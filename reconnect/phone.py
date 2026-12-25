"""A phone returns after its delete event has expired. Synthetic app protocol."""
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "field-checks"))
from db import check, postgres, sql


def read_snapshot(db):
    # The watermark and live rows must come from the same Postgres snapshot.
    return json.loads(sql(db, """
      SELECT json_build_object('project',p.id,'through',p.rev,'retained_after',p.floor,
        'rows',COALESCE((SELECT json_agg(json_build_array(id,rev,note) ORDER BY id)
          FROM visits WHERE project=p.id),'[]'::json))
      FROM projects p WHERE p.id=7;"""))


def replace(c, image, interrupt=False):
    project = image["project"]
    with c:
        # This example has one sync writer. Ignore responses older than the local copy.
        current = c.execute("SELECT rev FROM cursor WHERE project=?", (project,)).fetchone()[0]
        if current >= image["through"]:
            return
        c.execute("DELETE FROM cache WHERE project=?", (project,))
        c.executemany("INSERT INTO cache VALUES(?,?,?,?)",
                      [(project, *row) for row in image["rows"]])
        c.execute("UPDATE drafts SET review=1 WHERE project=?", (project,))
        if interrupt:
            raise InterruptedError
        c.execute("UPDATE cursor SET rev=? WHERE project=?", (image["through"], project))


def test(db, path):
    sql(db, """
      CREATE TABLE projects(id int PRIMARY KEY,rev int,floor int);
      CREATE TABLE visits(project int,id int,rev int,note text,PRIMARY KEY(project,id));
      INSERT INTO projects VALUES(7,8,6);
      INSERT INTO visits VALUES(7,2,8,'new'),(8,1,1,'other');
    """)
    c = sqlite3.connect(path)
    c.executescript("""
      CREATE TABLE cursor(project INTEGER PRIMARY KEY,rev INTEGER);
      CREATE TABLE cache(project INTEGER,id INTEGER,rev INTEGER,note TEXT,PRIMARY KEY(project,id));
      CREATE TABLE drafts(project INTEGER,id INTEGER,base INTEGER,note TEXT,review INTEGER);
      INSERT INTO cursor VALUES(7,4),(8,1);
      INSERT INTO cache VALUES(7,1,4,'gone'),(8,1,1,'other');
      INSERT INTO drafts VALUES(7,1,4,'unsent',0);
    """)
    snap = read_snapshot(db)
    check(4 < snap["retained_after"] and snap["through"] == 8, "unexpected cutoff")
    # Another device saves after the snapshot. It must remain eligible for catch-up.
    sql(db, """BEGIN; UPDATE projects SET rev=9 WHERE id=7;
               UPDATE visits SET rev=9,note='newer' WHERE project=7 AND id=2; COMMIT;""")
    try:
        replace(c, snap, interrupt=True)
    except InterruptedError:
        pass
    c.close()
    c = sqlite3.connect(path)
    check(c.execute("SELECT * FROM cache WHERE project=7").fetchall() == [(7,1,4,"gone")],
          "partial cache persisted")
    check(c.execute("SELECT rev FROM cursor WHERE project=7").fetchone() == (4,), "cursor skipped")
    check(c.execute("SELECT review FROM drafts").fetchone() == (0,), "partial review state")
    replace(c, snap)
    check(c.execute("SELECT * FROM cache ORDER BY project").fetchall()
          == [(7,2,8,"new"),(8,1,1,"other")], "stale or cross-project data")
    check(c.execute("SELECT * FROM drafts").fetchall() == [(7,1,4,"unsent",1)], "lost draft")
    rev = c.execute("SELECT rev FROM cursor WHERE project=7").fetchone()[0]
    check(rev == 8, "advanced past snapshot")
    check(sql(db, f"SELECT rev FROM visits WHERE project=7 AND rev>{rev};") == "9",
          "later change lost")
    check(sql(db, """UPDATE visits SET note='unsent' WHERE project=7 AND id=1 AND rev=4
                      RETURNING id;""") == "", "restored deleted record")
    replace(c, read_snapshot(db))
    replace(c, snap)
    check(c.execute("SELECT * FROM cache WHERE project=7").fetchall()
          == [(7,2,9,"newer")], "old response replaced newer data")
    c.close()
    print("interruption kept 4, reset to 8, caught 9, deleted visit absent, draft held for review")


if __name__ == "__main__":
    with TemporaryDirectory() as directory, postgres() as db:
        test(db, Path(directory) / "phone.sqlite")
