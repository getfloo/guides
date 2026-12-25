"""Use only disposable Postgres and Redis containers. No published ports."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import re
import secrets
import subprocess
import sys
import threading
import time

PG = "postgres:17-alpine@sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73"
REDIS = "redis:7-alpine@sha256:858f009f9709ce576febc734aa78b8f6d624b82571f9ddb6bda4377c833b3499"


def docker(*args, timeout=15):
    return subprocess.check_output(["docker", *args], timeout=timeout, text=True,
                                   stderr=subprocess.PIPE).strip()


def start(stack, image, *args):
    cid = docker("run", "-d", "--rm", "--network", "none", *args, image, timeout=180)
    stack.callback(docker, "rm", "-fv", cid)
    return cid


def exercise(pg, redis):
    def sql(query):
        return docker("exec", pg, "psql", "-XqAt", "-v", "ON_ERROR_STOP=1",
                      "-U", "postgres", "-c", query)

    def cache(*args):
        return docker("exec", redis, "redis-cli", "-e", "--raw", *args)

    until = time.monotonic() + 45
    while time.monotonic() < until:
        try:
            # Wait for TCP readiness past the image's temporary init server.
            docker("exec", pg, "pg_isready", "-h", "127.0.0.1", "-U", "postgres")
            if sql("SELECT 1") == "1" and cache("PING") == "PONG":
                break
        except subprocess.CalledProcessError:
            pass
        time.sleep(0.25)
    else:
        raise RuntimeError("Postgres or Redis did not become ready")

    table = "test_" + secrets.token_hex(6)
    sql(f"CREATE TABLE {table}(worker int PRIMARY KEY, value int NOT NULL)")
    written = threading.Barrier(2, timeout=30)

    def test(worker):
        key = f"{table}:{worker}"
        value = str(100 + worker)
        sql(f"INSERT INTO {table} VALUES ({worker},{value})")
        if cache("SET", key, value, "EX", "120") != "OK":
            raise RuntimeError("cache write failed")
        written.wait()
        if cache("GET", key) != value or cache("DEL", key) != "1":
            raise RuntimeError("parallel workers shared or lost a key")
        if cache("EXISTS", key) != "0":
            raise RuntimeError("unexpected cache hit")
        if sql(f"SELECT value FROM {table} WHERE worker={worker}") != value:
            raise RuntimeError("missing durable value")
        return value

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(test, (1, 2)))
        if results != ["101", "102"] or sql(f"SELECT count(*) FROM {table}") != "2":
            raise RuntimeError("incomplete parallel checks")
        print("two workers passed, cache keys removed, Postgres values 101 and 102")
    finally:
        sql(f"DROP TABLE {table}")


if __name__ == "__main__":
    with ExitStack() as stack:
        if len(sys.argv) == 1:
            pg = start(stack, PG, "-e", "POSTGRES_HOST_AUTH_METHOD=trust")
            redis = start(stack, REDIS)
        elif len(sys.argv) == 3 and all(re.fullmatch("[0-9a-f]{64}", s) for s in sys.argv[1:]):
            pg, redis = sys.argv[1:]
            for cid in (pg, redis):
                label = docker("inspect", "-f", '{{ index .Config.Labels "fixture" }}', cid)
                if label != "python-services":
                    raise SystemExit("Expected disposable Actions services")
        else:
            raise SystemExit("Run without arguments locally")
        exercise(pg, redis)
