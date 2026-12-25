"""Synthetic pgvector comparison. Python 3.10+, Docker, no external database."""
import argparse
import csv
import json
from pathlib import Path
import statistics
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "field-checks"))
import db

db.IMAGE = "pgvector/pgvector@sha256:cf134a767f474095eeba57e0117be8e568e011a63f33fbf252f14c9b760f8e6f"
SETTINGS = """
SET max_parallel_maintenance_workers=0;
SET max_parallel_workers_per_gather=0;
SET maintenance_work_mem='256MB';
SET jit=off;
SET hnsw.ef_search=40;
SET hnsw.iterative_scan=off;
"""
TABLES = ("exact_rows", "shared", "rebuilt", "isolated")
STAGES = (0, 1000, 10000, 100000)


def run(cmd, sql):
    return subprocess.check_output(cmd, input=SETTINGS + sql, text=True, timeout=300).strip()


def prepare(cmd, offset):
    run(cmd, f"""
    DROP SCHEMA IF EXISTS trial CASCADE;
    CREATE SCHEMA trial;
    GRANT USAGE ON SCHEMA trial TO reader;
    CREATE TABLE trial.a AS
      SELECT 1 AS tenant, c*50+n AS id, ARRAY[c*2000,19+n,0,0]::vector(4) AS v
      FROM generate_series(0,19) c CROSS JOIN generate_series(1,50) n;
    CREATE VIEW trial.b AS
      SELECT 2 AS tenant, 1000+n AS id,
        ARRAY[((n-1)%20)*2000, {offset}+((n*137)%4001)/10.0,
              ((n*23)%997)/997.0, ((n*71)%991)/991.0]::vector(4) AS v
      FROM generate_series(1,100000) n;
    """ + "".join(f"""
    CREATE TABLE trial.{t} AS SELECT * FROM trial.a ORDER BY id;
    ALTER TABLE trial.{t} ENABLE ROW LEVEL SECURITY;
    CREATE POLICY only_a ON trial.{t} FOR SELECT TO reader USING (tenant=1);
    GRANT SELECT ON trial.{t} TO reader;
    """ for t in TABLES))


def index_stage(cmd, table, before, total):
    t = "trial." + table
    kind = "(tenant)" if table == "exact_rows" else "USING hnsw (v vector_l2_ops) WITH (m=16, ef_construction=64)"
    statements = []
    if table == "rebuilt" and total:
        statements.append("DROP INDEX trial.rebuilt_idx;")
    insert = table != "isolated" and total > 0
    build = total == 0 or table == "rebuilt"
    for op in (
        f"INSERT INTO {t} SELECT * FROM trial.b WHERE id>{1000+before} AND id<={1000+total} ORDER BY id;" if insert else "",
        f"CREATE INDEX {table}_idx ON {t} {kind};" if build else "",
    ):
        if op:
            statements.extend(["SELECT clock_timestamp() AS started \\gset", op,
                               "SELECT round(1000*extract(epoch FROM clock_timestamp()-:'started'::timestamptz),2);"])
        else:
            statements.append("SELECT '-';")
    statements.extend([f"ANALYZE {t};", f"SELECT pg_relation_size('{t}_idx');",
                       f"SELECT count(*) FROM {t} WHERE tenant=2;"])
    write_ms, build_ms, size, b_count = run(cmd, "\n".join(statements)).splitlines()
    db.check(int(b_count) == (0 if table == "isolated" else total), "missing B rows")
    return write_ms, build_ms, size


def measure(cmd, table, out):
    sql = Path(__file__).with_name("measure.sql").read_text().replace("TBL", table)
    p = subprocess.run(cmd, input=SETTINGS + sql, capture_output=True, text=True, timeout=120)
    db.check(p.returncode == 0, p.stderr[-800:])
    db.check(p.stdout.strip() == "1000|0\n0", "reader scope: " + p.stdout[:120])
    plans, samples = [], []
    for line in p.stderr.splitlines():
        if "PLAN " in line and "NOTICE:" in line:
            plans.append(json.loads(line.split("PLAN ", 1)[1]))
        if "SAMPLE " in line and "NOTICE:" in line:
            samples.append(json.loads(line.split("SAMPLE ", 1)[1]))
    db.check(len(plans) == 20 and len(samples) == 200, f"missing samples: {p.stderr[:200]}")
    for plan in plans:
        db.check(f'"Index Name": "{table}_idx"' in json.dumps(plan), "unexpected plan")
    out.write_text(json.dumps(dict(plans=plans, samples=samples), indent=1) + "\n")
    hits, short, times = 0, 0, []
    for q, ids, elapsed in samples:
        # In cluster q, A rows have distances 20..69. Other clusters are >=2000 away.
        truth = list(range(q*50+1, q*50+11))
        db.check(len(set(ids)) == len(ids) and all(1 <= i <= 1000 for i in ids), "invalid IDs")
        if table == "exact_rows":
            db.check(ids == truth, "ground truth changed")
        hits += len(set(ids).intersection(truth))
        short += len(ids) < 10
        times.append(elapsed)
    return hits / 2000, short, statistics.median(times), sorted(times)[189]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new local directory")
    parser.add_argument("--through", type=int, choices=STAGES, default=100000)
    args = parser.parse_args()
    args.output.mkdir()
    with db.postgres() as cmd, (args.output / "results.csv").open("w", newline="") as f:
        cmd = cmd + ["-v", "VERBOSITY=terse"]
        version = run(cmd, """CREATE EXTENSION vector; CREATE ROLE reader;
           SELECT current_setting('server_version'), extversion FROM pg_extension WHERE extname='vector';""")
        print(version, flush=True)
        (args.output / "version.txt").write_text(version + "\n")
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow("distance,b_rows,arm,insert_ms,build_ms,index_bytes,recall_at_10,underfilled_of_200,median_ms,p95_ms".split(","))
        for distance, offset in (("near", 0), ("far", 3000)):
            prepare(cmd, offset)
            before = 0
            for total in STAGES:
                for table in TABLES:
                    path = args.output / f"{distance}-{total}-{table}.json"
                    row = [distance, total, table, *index_stage(cmd, table, before, total),
                           *measure(cmd, table, path)]
                    print(*row, flush=True)
                    writer.writerow(row)
                    f.flush()
                before = total
                if total == args.through:
                    break


if __name__ == "__main__":
    main()
