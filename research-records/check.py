"""Local Postgres exercises on synthetic research records. No cloud clients."""
import argparse
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "field-checks"))
from db import check, postgres, sql
from kits import session, wait_for


PG19 = "postgres@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8"


def receipts(db):
    # Expected snapshot, target, approved key ID and marker from outside the restore.
    expected = {
        "before": ("snap-a", "review_a", "key-1", "batch-81|4"),
        "after": ("snap-b", "review_b", "key-2", "batch-81|5"),
    }
    sql(db, "CREATE TABLE marker(batch text PRIMARY KEY, revision int);")
    reads = {}
    for revision, target in [(4, "review_a"), (5, "review_b")]:
        sql(db, f"""INSERT INTO marker VALUES ('batch-81',{revision})
                    ON CONFLICT (batch) DO UPDATE SET revision=excluded.revision;""")
        dump = subprocess.check_output(db[:db.index("psql")] +
                                       ["pg_dump", "-U", "postgres", "postgres"], text=True)
        sql(db, f"CREATE DATABASE {target};")
        copy = db + ["-d", target]
        sql(copy, dump)
        reads[target] = sql(copy, "SELECT batch,revision FROM marker;")

    # Synthetic evidence for two different key IDs. No encryption is performed.
    requests = {"before": ("snap-a", "review_a"), "after": ("snap-b", "review_b")}
    snapshots = {"snap-a": "key-1", "snap-b": "key-2"}
    targets = {"review_a": "key-1", "review_b": "key-2"}

    def matches(events, sources, destinations, results):
        for event, (source, target, key, marker) in expected.items():
            if (events.get(event) != (source, target) or sources.get(source) != key
                    or destinations.get(target) != key or results.get(target) != marker):
                return False
        return True

    check(matches(requests, snapshots, targets, reads), "missing expected evidence")
    check(not matches(requests, snapshots, targets, {}), "request accepted without a read")
    check(not matches(requests, snapshots, targets, dict(reads, review_b=reads["review_a"])),
          "old marker passed on the new target")
    check(not matches(requests, snapshots, dict(targets, review_b="key-1"), reads),
          "wrong target key accepted")
    check(not matches(requests, {"snap-b": "key-2"}, targets, reads), "missing snapshot key accepted")
    swapped = dict(requests, before=("snap-a", "review_b"))
    check(not matches(swapped, snapshots, targets, reads), "wrong restore request accepted")
    print("receipts: revisions 4 and 5 restored locally, five incomplete or mixed records rejected")


def dataset(db):
    sql(db, (HERE / "dataset.sql").read_text())

    def state():
        return sql(db, """SELECT published, (SELECT count(*) FROM jobs),
                          (SELECT count(*) FROM required WHERE verified)
                          FROM datasets WHERE rev=5;""")

    def finish_file(file, attempt, path):
        data = path.read_bytes()
        # File names and counters are test constants. The manifest comes from the producer.
        return sql(db, f"""UPDATE required SET verified=true
            WHERE rev=5 AND file='{file}' AND attempt={attempt} AND NOT verified
              AND expected_bytes={len(data)} AND expected_sha='{sha256(data).hexdigest()}'
            RETURNING file;""")

    with TemporaryDirectory() as root:
        trace, calibration = Path(root) / "trace", Path(root) / "calibration"
        trace.write_bytes(b"reading=42")
        check(finish_file("trace", 1, trace) == "trace", "trace rejected")
        calibration.write_bytes(b"offset=")
        check(not finish_file("calibration", 1, calibration), "short upload accepted")
        sql(db, "SELECT publish(5);")
        check(state() == "f|0|1", "partial dataset published")
        sql(db, """UPDATE datasets SET instrument='meter-1' WHERE rev=5;
                   UPDATE required SET attempt=2 WHERE rev=5 AND file='calibration' AND NOT verified;
                   SELECT publish(5);""")
        old = Path(root) / "old-attempt"
        old.write_bytes(b"offset=2")
        check(not finish_file("calibration", 1, old), "retired upload accepted")
        calibration.write_bytes(b"offset=3")
        check(not finish_file("calibration", 2, calibration), "same-length corruption accepted")
        sql(db, "SELECT publish(5);")
        check(state() == "f|0|1", "bad completion published")
        calibration.write_bytes(b"offset=2")
        check(finish_file("calibration", 2, calibration) == "calibration", "repair rejected")
        # Both files are present. A missing instrument ID still prevents publication.
        sql(db, "UPDATE datasets SET instrument=NULL; SELECT publish(5);")
        check(state() == "f|0|2", "published without instrument metadata")
        sql(db, "UPDATE datasets SET instrument='meter-1';")
        sql(db, "BEGIN; SELECT publish(5);")  # disconnect before commit
        check(state() == "f|0|2", "aborted publication leaked")

        first = session(db, "first", "BEGIN; SELECT publish(5);")
        wait_for(db, "SELECT FROM pg_stat_activity WHERE application_name='first' AND state='idle in transaction'")
        second = session(db, "second", "SELECT publish(5);")
        wait_for(db, """SELECT FROM pg_stat_activity a, pg_stat_activity b
            WHERE a.application_name='first' AND b.application_name='second'
              AND a.pid = ANY(pg_blocking_pids(b.pid))""")
        for process, end in [(first, "COMMIT;\n"), (second, "")]:
            _, err = process.communicate(end, timeout=15)
            check(process.returncode == 0, err)
        sql(db, "SELECT publish(5);")
        check(state() == "t|1|2", "expected one job and both inputs")
    print("dataset: short, stale and wrong bytes rejected, rollback invisible, two publishers left one job")


def recall(db):
    sql(db, (HERE / "recall.sql").read_text())

    def held():
        return sql(db, "SELECT report FROM held_reports ORDER BY report;")

    check(not held(), "report held before notice")
    sql(db, "BEGIN; INSERT INTO withdrawn VALUES ('cal-2');")
    check(not held(), "uncommitted withdrawal leaked")
    sql(db, "INSERT INTO withdrawn VALUES ('cal-2') ON CONFLICT DO NOTHING;" * 2)
    check(held() == "report-a\nreport-b", "missed indirect impact or duplicated a report")
    sql(db, """INSERT INTO depends_on VALUES ('report-d','report-a');
               INSERT INTO published VALUES ('report-d',4);""")
    check(held() == "report-a\nreport-b\nreport-d", "late derivative escaped review")
    check(sql(db, "SELECT report FROM published EXCEPT SELECT report FROM held_reports;")
          == "report-c", "unrelated report affected")
    check(sql(db, "SELECT count(*),sum(rev) FROM published;") == "4|10", "changed original reports")
    print("recall: A and B affected, late D caught, C clear, four published revisions retained")


if __name__ == "__main__":
    cases = {"receipts": receipts, "dataset": dataset, "recall": recall}
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=cases)
    case = parser.parse_args().case
    with postgres(image=PG19) as db:
        version = sql(db, "SELECT version();")
        check(sql(db, "SHOW server_version_num;") == "190000",
              f"expected PostgreSQL 19.0, got {version}")
        print(version)
        cases[case](db)
