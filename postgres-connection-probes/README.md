# Compare direct clients, a bounded pool, and client connection timing

With Docker and uv installed, run from the repo root:

```bash
uv run --no-project --python 3.12 --with 'psycopg[binary,pool]==3.2.13' python postgres-connection-probes/check_pool.py
uv run --no-project --python 3.12 --with 'psycopg[binary,pool]==3.2.13' python postgres-connection-probes/sample_connection.py
```

The first test triggers the third connection refusal on a two-slot local role, then finishes four tasks through up to two pooled connections. The second uses one already-running local server to record seven fresh connects, seven first queries and seven reused queries. The temporary Docker container is removed. No provider performance or hosted database behavior is tested.
