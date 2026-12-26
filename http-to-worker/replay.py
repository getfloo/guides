"""Local HTTP and worker replacement. Receiver records are fabricated test data."""
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Thread
import unittest


@dataclass(frozen=True)
class Observation:
    revision: str
    source: str = "192.0.2.8"  # documentation address
    identity: str = "statement-reader"
    runtime: str = "importer"
    env: str = "prod"


def confirmed(before, after):
    """Require an authenticated receiver observation for each expected revision."""
    return (before == Observation("v1") and after == Observation("v2"))


def consume(path, revision, crash):
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            job = db.execute("SELECT period FROM jobs WHERE ack=0").fetchone()
            if not job:
                return
            # Record the first import and its lines as a unit. A retry can finish
            # the acknowledgement without calling the external reader again.
            created = db.execute("INSERT INTO imports VALUES (?, ?) ON CONFLICT(period) DO NOTHING",
                                 (*job, revision))
            if created.rowcount:
                db.executemany("INSERT INTO lines VALUES (?, ?)", [(job[0], 1), (job[0], 2)])
        if crash:
            raise SystemExit(23)  # committed, but the queue still shows pending
        with db:
            db.execute("UPDATE jobs SET ack=1 WHERE period=?", job)


def get(port, path):
    with closing(HTTPConnection("127.0.0.1", port, timeout=4)) as conn:
        conn.request("GET", path)
        response = conn.getresponse()
        return response.status, response.getheader("Content-Type"), response.read()


@contextmanager
def serve(respond):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, kind, body = respond(self.path)
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


class Replay(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "queue.db"
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE jobs(period TEXT PRIMARY KEY, ack INTEGER);
                INSERT INTO jobs VALUES ('sample-day', 0);
                CREATE TABLE imports(period TEXT PRIMARY KEY, revision TEXT);
                CREATE TABLE lines(period TEXT, line INTEGER, PRIMARY KEY(period, line));
            """)

    def api(self, path):
        if path != "/api/statement":
            return 404, "text/plain", b""
        with closing(sqlite3.connect(self.path)) as db:
            count, = db.execute("SELECT count(*) FROM lines").fetchone()
        return 200, "application/json", json.dumps({"private": "fixture-7", "rows": count}).encode()

    def worker(self, version, stop):
        result = subprocess.run([sys.executable, "-B", __file__, "consume", str(self.path),
                                 version, stop], timeout=10)
        self.assertEqual(result.returncode, 23 if stop == "stop" else 0)

    def test_web_is_not_the_internal_api(self):
        with serve(self.api) as api:
            def web(path):
                if path == "/status":
                    code, kind, body = get(api, "/api/statement")
                    if code == 200 and kind == "application/json":
                        return 200, kind, json.dumps({"rows": json.loads(body)["rows"]}).encode()
                    return 503, "text/plain", b""
                return 200, "text/html", b"<title>Dashboard</title>"

            with serve(web) as public:
                self.assertIn(b"fixture-7", get(api, "/api/statement")[2])
                for path in ("/api/statement", "/importer"):
                    code, kind, body = get(public, path)
                    self.assertEqual((code, kind), (200, "text/html"))
                    self.assertNotIn(b"fixture-7", body)
                self.assertEqual(get(public, "/status"), (200, "application/json", b'{"rows": 0}'))
                self.worker("v1", "stop")
                self.worker("v2", "resume")
                self.assertEqual(get(public, "/status"), (200, "application/json", b'{"rows": 2}'))

    def test_lost_ack(self):
        self.worker("v1", "stop")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT ack FROM jobs").fetchone(), (0,))
            self.assertEqual(db.execute("SELECT count(*) FROM lines").fetchone(), (2,))
            self.worker("v2", "resume")
            self.assertEqual(db.execute("SELECT ack FROM jobs").fetchone(), (1,))
            self.assertEqual(db.execute("SELECT revision FROM imports").fetchall(), [("v1",)])
            self.assertEqual(db.execute("SELECT count(*) FROM lines").fetchone(), (2,))

    def test_changed_source_or_identity(self):
        old, new = Observation("v1"), Observation("v2")
        self.assertTrue(confirmed(old, new))
        self.assertFalse(confirmed(old, replace(new, source="192.0.2.9")))
        self.assertFalse(confirmed(old, replace(new, identity="different-reader")))

    def test_wrong_runtime_or_revision(self):
        old, new = Observation("v1"), Observation("v2")
        for observed in (None, old, replace(new, runtime="web"), replace(new, runtime="cron")):
            self.assertFalse(confirmed(old, observed))

    def test_non_prod_cannot_prove_prod(self):
        for env in ("dev", "preview"):
            self.assertFalse(confirmed(Observation("v1"), Observation("v2", env=env)))


if __name__ == "__main__":
    if sys.argv[1:2] == ["consume"]:
        consume(sys.argv[2], sys.argv[3], sys.argv[4] == "stop")
    else:
        unittest.main(verbosity=2)
