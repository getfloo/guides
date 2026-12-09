"""Time identical queries on fresh and reused client connections locally."""
import statistics
from time import perf_counter

import psycopg
from local_db import local_db


def elapsed(start):
    return round((perf_counter() - start) * 1000, 3)


samples = {"fresh_connect": [], "first_query": [], "reused_query": []}
with local_db() as dsn:
    for _ in range(7):
        start = perf_counter()
        with psycopg.connect(dsn, autocommit=True, connect_timeout=2) as conn:
            samples["fresh_connect"].append(elapsed(start))
            for label in ("first_query", "reused_query"):
                start = perf_counter()
                assert conn.execute("SELECT 7").fetchone() == (7,)
                samples[label].append(elapsed(start))
for metric, values in samples.items():
    assert len(values) == 7 and all(v >= 0 for v in values)
    print(metric, "n=7", "ms=", values, "median=", statistics.median(values))
print("Server was already started; only fresh clients and reused queries were compared.")
