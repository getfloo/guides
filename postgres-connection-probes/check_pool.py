"""Raise an actual Postgres role limit and show bounded connection reuse."""
from concurrent.futures import ThreadPoolExecutor
from secrets import token_hex

import psycopg
from psycopg import sql
from psycopg_pool import ConnectionPool
from local_db import local_db


with local_db() as dsn:
    secret = token_hex(16)
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE ROLE worker LOGIN PASSWORD {} CONNECTION LIMIT 2")
                      .format(sql.Literal(secret)))
    user_dsn = dsn + " user=worker password=" + secret
    with psycopg.connect(user_dsn) as a, psycopg.connect(user_dsn) as b:
        try:
            with psycopg.connect(user_dsn):
                raise AssertionError("third direct client crossed role limit")
        except psycopg.OperationalError as exc:
            assert "too many connections" in str(exc).lower()
        assert a.execute("SELECT 1").fetchone() == b.execute("SELECT 1").fetchone() == (1,)

    def work(pool, value):
        with pool.connection() as conn:
            return conn.execute("SELECT pg_backend_pid(), %s::int", (value,)).fetchone()

    with ConnectionPool(user_dsn, min_size=2, max_size=2, open=False) as pool:
        pool.wait(timeout=6)
        with ThreadPoolExecutor(max_workers=4) as workers:
            submitted = [workers.submit(work, pool, i) for i in range(4)]
            results = [attempt.result(timeout=8) for attempt in submitted]
    assert sorted(value for _, value in results) == [0,1,2,3]
    assert 1 <= len({pid for pid, _ in results}) <= 2
print("A third direct client was refused; four queued tasks reused at most two connections.")
