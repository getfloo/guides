"""Two local HTTP API versions, one disposable Postgres. No published database port."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import subprocess as sp
from threading import Thread
from time import sleep
import unittest

IMAGE = "postgres:17-alpine@sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73"
LOCAL = "127.0.0.1"


@contextmanager
def database():
    db = sp.check_output(["docker", "run", "--rm", "-d", "--network", "none",
                          "-e", "POSTGRES_HOST_AUTH_METHOD=trust", IMAGE],
                         text=True, timeout=180).strip()
    try:
        for _ in range(60):
            if sp.run(["docker", "exec", db, "pg_isready", "-q", "-U", "postgres",
                       "-h", LOCAL], timeout=5).returncode == 0:
                break
            sleep(0.5)
        else:
            raise TimeoutError("Postgres did not start")

        def query(sql):
            return sp.check_output(["docker", "exec", db, "psql", "-XqAt", "-U", "postgres",
                                    "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose",
                                    "-c", sql], text=True, timeout=10, stderr=sp.PIPE).strip()

        yield query
    finally:
        sp.run(["docker", "rm", "-fv", db], check=True, timeout=30, stdout=sp.DEVNULL)


@contextmanager
def api(query, version):
    # Both APIs use an explicit projection. A never knows the bin column exists.
    fields = "id,qty,revision" + (",bin" if version == "B" else "")

    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, payload):
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps([version, payload]).encode())

        def do_GET(self):
            row = query(f"SELECT row_to_json(o) FROM (SELECT {fields} FROM orders WHERE id=1) o")
            self.reply(200, json.loads(row))

        def do_PATCH(self):
            # The only variable SQL input is a bounded integer revision.
            expected = self.headers.get("X-Revision", "")
            if not (expected.isascii() and expected.isdigit() and len(expected) <= 6):
                return self.reply(400, None)
            change = "bin='B7'" if version == "B" else "qty=3"
            updated = query(f"UPDATE orders SET {change},revision=revision+1 "
                            f"WHERE id=1 AND revision={int(expected)} RETURNING revision")
            self.reply(200 if updated else 409, updated)

        def log_message(self, *_):
            pass

    with HTTPServer((LOCAL, 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def call(port, revision=None):
    with closing(HTTPConnection(LOCAL, port, timeout=15)) as client:
        if revision is None:
            client.request("GET", "/orders/1")
        else:
            client.request("PATCH", "/orders/1", headers={"X-Revision": str(revision)})
        response = client.getresponse()
        version, data = json.loads(response.read())
        return response.status, version, data


class Rehearsal(unittest.TestCase):
    def test_revert_code_with_new_data(self):
        with database() as sql:
            sql("CREATE TABLE orders(id int PRIMARY KEY,qty int,revision int);"
                "INSERT INTO orders VALUES (1,2,1)")
            with api(sql, "A") as old:
                before = {"id": 1, "qty": 2, "revision": 1}
                self.assertEqual(call(old), (200, "A", before))
                sql("ALTER TABLE orders ADD COLUMN bin text")
                with self.assertRaises(sp.CalledProcessError) as failed:
                    sql("ALTER TABLE orders ALTER COLUMN bin SET NOT NULL")
                self.assertIn("23502", failed.exception.stderr)
                with api(sql, "B") as new:
                    self.assertEqual(call(new), (200, "B", dict(before, bin=None)))
                    self.assertEqual(call(new, 1), (200, "B", "2"))
                    self.assertEqual(call(old), (200, "A", dict(before, revision=2)))
                    self.assertEqual(call(old, 1)[:2], (409, "A"))
                    self.assertEqual(call(new), (200, "B", dict(before, revision=2, bin="B7")))

                # B is offline. Re-read and retry only the quantity edit through A.
                fresh = call(old)[2]
                self.assertEqual(call(old, fresh["revision"]), (200, "A", "3"))
                after = {"id": 1, "qty": 3, "revision": 3}
                self.assertEqual(call(old), (200, "A", after))
                with api(sql, "B") as restarted:
                    self.assertEqual(call(restarted), (200, "B", dict(after, bin="B7")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
