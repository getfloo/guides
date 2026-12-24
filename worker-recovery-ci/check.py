"""Test a queue consumer losing its Postgres session before commit."""
from pathlib import Path
import os
import select
import subprocess as sp
import time
import uuid

IMAGE = Path(__file__).with_name("image.txt").read_text().strip()
CONTAINER = "worker-recovery-" + uuid.uuid4().hex[:12]
PSQL = ["docker", "exec", "-i", CONTAINER, "psql", "-U", "postgres",
        "-XAtq", "-v", "ON_ERROR_STOP=1"]
PROCESS = """
  WITH claimed AS (
    SELECT id FROM jobs WHERE completed_at IS NULL
    ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED
  ), finished AS (
    UPDATE jobs j SET completed_at=clock_timestamp()
    FROM claimed c WHERE j.id=c.id RETURNING j.id, j.sum_cents
  )
  INSERT INTO reports(job_id, cents) SELECT id, sum_cents FROM finished
  RETURNING job_id;
"""
STATE = """
  SELECT (SELECT count(*) FROM jobs WHERE completed_at IS NULL),
         count(*), coalesce(sum(cents), 0) FROM reports;
"""


def output(*args, data=""):
    return sp.check_output(args, input=data, text=True, timeout=30).strip()


def expect(actual, expected):
    if actual != expected:
        raise AssertionError(f"expected {expected!r}, got {actual!r}")


def sql(query):
    return output(*PSQL, data="SET statement_timeout = '3s';\n" + query)


def replay():
    sql("""
      CREATE TABLE jobs(id int PRIMARY KEY, sum_cents int NOT NULL,
                        completed_at timestamptz);
      CREATE TABLE reports(job_id int PRIMARY KEY REFERENCES jobs, cents int NOT NULL);
      INSERT INTO jobs VALUES (7, 4200, NULL);
    """)
    # Keep the first transaction open until the other client has tried to claim.
    with sp.Popen(PSQL, text=True, stdin=sp.PIPE, stdout=sp.PIPE) as worker:
        try:
            worker.stdin.write("BEGIN;\n" + PROCESS)
            worker.stdin.flush()
            if not select.select([worker.stdout], [], [], 10)[0]:
                raise TimeoutError("first claim did not start")
            expect(worker.stdout.readline().strip(), "7")
            expect(sql(PROCESS), "")
            expect(sql(STATE), "1|0|0")
            print("busy: second worker skipped job 7, no partial report visible")
        finally:
            # Closing psql without COMMIT drops the pending write and frees the row.
            worker.stdin.close()
            try:
                worker.wait(timeout=10)
            except sp.TimeoutExpired:
                worker.kill()
                raise
    expect(worker.returncode, 0)
    expect(sql(STATE), "1|0|0")
    expect(sql(PROCESS), "7")
    expect(sql(STATE), "0|1|4200")
    print("retry: one completed job and one report for 4200 cents")
    # Simulate a scheduler tick after the successful worker lost its reply.
    expect(sql(PROCESS), "")
    expect(sql(STATE), "0|1|4200")
    print("replay: no pending job, one unchanged report")


def main():
    endpoint = output("docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
    if not endpoint.startswith("unix://") or not os.getenv("DOCKER_HOST", endpoint).startswith("unix://"):
        raise SystemExit("Use a local Docker engine on a Unix socket")
    output("docker", "run", "--rm", "--pull=never", "-d", "--name", CONTAINER,
           "--network=none", "-e", "POSTGRES_HOST_AUTH_METHOD=trust", IMAGE)
    try:
        for _ in range(60):
            if sp.run(["docker", "exec", CONTAINER, "pg_isready", "-q", "-U", "postgres",
                       "-h", "127.0.0.1"], timeout=4).returncode == 0:
                break
            time.sleep(0.25)
        else:
            raise TimeoutError("Postgres did not become ready")
        replay()
    finally:
        output("docker", "rm", "-fv", CONTAINER)


if __name__ == "__main__":
    main()
