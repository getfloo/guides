"""Start a disposable loopback-only Postgres for public synthetic tests."""
from contextlib import contextmanager
from secrets import token_hex
import subprocess
import time

import psycopg


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=30).strip()


@contextmanager
def local_db():
    password = token_hex(16)
    name = "floo-local-connection-fixture-" + token_hex(5)
    docker("run", "--rm", "-d", "--name", name, "-p", "127.0.0.1::5432",
           "-e", f"POSTGRES_PASSWORD={password}", "postgres:17-alpine")
    try:
        port = int(docker("port", name, "5432/tcp").rsplit(":", 1)[1])
        dsn = f"host=127.0.0.1 port={port} dbname=postgres user=postgres password={password}"
        for _ in range(30):
            try:
                with psycopg.connect(dsn, connect_timeout=2) as conn:
                    conn.execute("SELECT 1").fetchone()
                break
            except psycopg.OperationalError:
                time.sleep(0.5)
        else:
            raise RuntimeError("isolated Postgres failed to start")
        yield dsn
    finally:
        docker("rm", "-fv", name)
