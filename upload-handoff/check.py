"""Small file simulation, real PostgreSQL queue and notifications. No hosted calls."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import queue
import subprocess
import tempfile
import threading
import time
import unittest

IMAGE = "postgres:17-alpine@sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73"
PSQL = ("psql", "-XqAt", "-U", "postgres", "-v", "ON_ERROR_STOP=1")
PARTS = (b"first-", b"middle-", b"last")
EXPECTED = b"".join(PARTS)
DIGEST = hashlib.sha256(EXPECTED).digest()


@contextmanager
def database():
    container = subprocess.check_output([
        "docker", "run", "--rm", "-d", "--network", "none",
        "-e", "POSTGRES_HOST_AUTH_METHOD=trust", IMAGE
    ], text=True, timeout=180).strip()
    try:
        for _ in range(60):
            if subprocess.run(["docker", "exec", container, "pg_isready", "-q", "-U",
                               "postgres", "-h", "127.0.0.1"], timeout=5).returncode == 0:
                break
            time.sleep(0.5)
        else:
            raise TimeoutError("Postgres did not start")
        yield container
    finally:
        subprocess.run(["docker", "rm", "-f", container], check=True,
                       stdout=subprocess.DEVNULL, timeout=30)


def sql(container, query):
    return subprocess.check_output(["docker", "exec", container, *PSQL, "-c", query],
                                   text=True, timeout=10).strip()


@contextmanager
def listener(container):
    # The same session must subscribe, scan and wait. Bound each read.
    args = ["docker", "exec", "-i", container, *PSQL]
    with subprocess.Popen(args, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as proc:
        output = queue.Queue()

        def drain():
            for line in proc.stdout:
                output.put(line.rstrip())

        thread = threading.Thread(target=drain, daemon=True)
        thread.start()

        def send(query):
            proc.stdin.write(query + "\n\\echo END\n")
            proc.stdin.flush()
            rows = []
            while (line := output.get(timeout=10)) != "END":
                rows.append(line)
            return rows

        try:
            send("LISTEN upload_ready;")  # psql autocommits before returning
            yield send
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            thread.join(timeout=5)


def missing_lengths(size, accepted):
    """Metadata only. Compare part lengths before checking content separately."""
    width = 16 * 1024 * 1024
    expected = {n: min(width, size - offset)
                for n, offset in enumerate(range(0, size, width), 1)}
    if accepted.keys() - expected.keys():
        raise ValueError("unexpected part")
    return {n: length for n, length in expected.items() if accepted.get(n) != length}


def resume(parts):
    # Simulate a remote inventory. Only part 1 still matches the local file.
    resent = []
    for number, data in enumerate(PARTS, 1):
        if parts.get(number) != data:
            parts[number] = data
            resent.append(number)
    return resent


def publish(container, version, data, *, rollback=False):
    # The caller reads the exact completed version. No multipart ETag comparison.
    if len(data) != len(EXPECTED) or hashlib.sha256(data).digest() != DIGEST:
        raise ValueError("wrong bytes")
    if type(version) is not int:
        raise ValueError("expected a numeric fixture version")
    finish = "ROLLBACK" if rollback else "COMMIT"
    return sql(container, f"""
        BEGIN;
        WITH ready AS (
            UPDATE uploads SET verified=true
            WHERE id=7 AND version={version} AND NOT verified
            RETURNING id, version
        ), added AS (
            INSERT INTO jobs SELECT * FROM ready RETURNING id
        )
        SELECT pg_notify('upload_ready', 'scan') FROM added;
        {finish};
    """)


SCAN = "SELECT id,version FROM jobs ORDER BY id;"


class Handoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        context = database()
        cls.container = context.__enter__()
        cls.addClassCleanup(context.__exit__, None, None, None)
        sql(cls.container, """
            CREATE TABLE uploads(id int PRIMARY KEY, version int, verified bool);
            CREATE TABLE jobs(id int, version int, PRIMARY KEY(id,version));
        """)

    def setUp(self):
        sql(self.container, "TRUNCATE jobs, uploads; INSERT INTO uploads VALUES (7,2,false)")

    def test_decimal_gb_and_partial_tail(self):
        accepted = {n: 16 * 1024 * 1024 for n in range(1, 101)}
        missing = missing_lengths(2_000_000_000, accepted)
        self.assertEqual(list(missing), list(range(101, 121)))
        self.assertEqual(sum(missing.values()), 322_278_400)
        self.assertEqual(len(missing_lengths(2 * 1024**3, accepted)), 28)
        accepted.update(missing)
        accepted[120] -= 1
        self.assertEqual(missing_lengths(2_000_000_000, accepted), {120: missing[120]})
        with self.assertRaises(ValueError):
            missing_lengths(2_000_000_000, accepted | {121: 1})

    def test_resume_after_lost_completion_reply(self):
        with tempfile.TemporaryDirectory() as tmp:
            parts = {1: PARTS[0], 2: b"mid"}
            self.assertEqual(resume(parts), [2, 3])
            key = Path(tmp) / "video-v2"
            key.write_bytes(b"".join(parts[n] for n in sorted(parts)))
            # Storage accepted completion. The first reply never reached the API.
            self.assertEqual(sql(self.container, SCAN), "")
            for _ in range(2):
                publish(self.container, 2, key.read_bytes())
            self.assertEqual(sql(self.container, SCAN), "7|2")

    def test_damaged_or_stale(self):
        for data in (EXPECTED[:-1], EXPECTED[:-1] + b"!"):
            with self.assertRaises(ValueError):
                publish(self.container, 2, data)
        publish(self.container, 1, EXPECTED)
        self.assertEqual(sql(self.container, SCAN), "")

    def test_listener_offline_at_commit(self):
        publish(self.container, 2, EXPECTED)
        with listener(self.container) as scan:
            self.assertEqual(scan(SCAN), ["7|2"])

    def test_rollback_then_commit(self):
        with listener(self.container) as scan:
            publish(self.container, 2, EXPECTED, rollback=True)
            self.assertEqual(scan(SCAN), [])
            self.assertEqual(sql(self.container, "SELECT verified FROM uploads"), "f")
            publish(self.container, 2, EXPECTED)
            rows = scan(SCAN)
            self.assertIn("7|2", rows)
            self.assertTrue(any("upload_ready" in line and "scan" in line for line in rows), rows)
            publish(self.container, 2, EXPECTED)
            self.assertEqual(scan(SCAN), ["7|2"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
