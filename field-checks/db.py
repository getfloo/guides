"""Start a disposable, network-isolated Postgres for synthetic SQL only."""

from contextlib import contextmanager
import subprocess
import time

IMAGE = "postgres:17-alpine@sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


@contextmanager
def postgres(*, logical=False, image=IMAGE):
    settings = ["-c", "wal_level=logical"] if logical else []
    name = subprocess.check_output([
        "docker", "run", "--rm", "-d", "--network", "none",
        "-e", "POSTGRES_HOST_AUTH_METHOD=trust", image, *settings
    ], text=True).strip()
    try:
        for _ in range(60):
            if subprocess.run(["docker", "exec", name, "pg_isready", "-q",
                               "-h", "127.0.0.1", "-U", "postgres"]).returncode == 0:
                break
            time.sleep(0.5)
        else:
            raise RuntimeError("Postgres did not start")
        yield ["docker", "exec", "-i", name, "psql", "-XqAt", "-U", "postgres",
               "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose"]
    finally:
        subprocess.run(["docker", "rm", "-fv", name], check=True, stdout=subprocess.DEVNULL)


def sql(cmd, statements):
    return subprocess.check_output(cmd, input=statements, text=True, timeout=20).strip()
