"""Synthetic scanner -> local TCP bridge -> local HTTP inventory API."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from socket import create_connection
from socketserver import StreamRequestHandler, ThreadingTCPServer
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest


class Inventory(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_error(self, code, *args, **kwargs):
        self.server.last_error = code
        super().send_error(code, *args, **kwargs)

    def do_POST(self):
        event, sku, units = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with closing(sqlite3.connect(self.server.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT sku, units FROM receipts WHERE id=?", (event,)).fetchone()
            if old is not None:
                code = 200 if old == (sku, units) else 409
            else:
                changed = db.execute(
                    "UPDATE stock SET qty=qty-? WHERE sku=? AND qty>=?", (units, sku, units)
                )
                code = 409
                if changed.rowcount == 1:
                    db.execute("INSERT INTO receipts VALUES (?, ?, ?)", (event, sku, units))
                    code = 201
        # Commit both changes before replying. Simulate a lost first receipt.
        if self.server.drop_reply:
            self.server.drop_reply = False
            return
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()


class Bridge(StreamRequestHandler):
    def handle(self):
        self.request.settimeout(3)
        # The device reuses its unique scan ID across retries. TCP reads can split a line.
        match = re.fullmatch(rb"SCAN ([A-Z0-9]{1,20}) ([A-Z0-9]{1,20}) ([1-9][0-9]?)\n",
                             self.rfile.readline(64))
        if not match:
            self.wfile.write(b"INVALID\n")
            return
        event, sku, units = match.groups()
        body = json.dumps([event.decode(), sku.decode(), int(units)])
        try:
            with closing(HTTPConnection(*self.server.api, timeout=3)) as client:
                client.request("POST", "/scans", body, {"Content-Type": "application/json"})
                with client.getresponse() as response:
                    result = {201: b"OK", 200: b"OK", 409: b"CONFLICT"}.get(response.status, b"RETRY")
        except (HTTPException, OSError):
            result = b"RETRY"
        self.wfile.write(result + b"\n")


@contextmanager
def serve(kind, handler, **fields):
    with kind(("127.0.0.1", 0), handler) as server:
        for key, value in fields.items():
            setattr(server, key, value)
        thread = Thread(target=server.serve_forever, args=(0.025,))
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def scan(address, frame=b"SCAN S7 A2 2\n"):
    with create_connection(address, timeout=5) as sock, sock.makefile("rb") as reply:
        sock.sendall(frame[:3])
        sock.sendall(frame[3:])
        return reply.readline()


class Scanner(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "inventory.db"
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE stock (sku TEXT PRIMARY KEY, qty INTEGER CHECK (qty >= 0));
                INSERT INTO stock VALUES ('A2', 10);
                CREATE TABLE receipts (id TEXT PRIMARY KEY, sku TEXT, units INTEGER);
            """)

    def state(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT qty, (SELECT count(*) FROM receipts) FROM stock").fetchone()

    def api(self, drop=False):
        return serve(ThreadingHTTPServer, Inventory, path=self.path, drop_reply=drop)

    def bridge(self, api):
        return serve(ThreadingTCPServer, Bridge, api=api.server_address)

    def test_http_listener_cannot_interpret_scan(self):
        with self.api() as api:
            self.assertNotEqual(scan(api.server_address), b"OK\n")
            self.assertEqual(api.last_error, 400)
        self.assertEqual(self.state(), (10, 0))

    def test_lost_ack_and_restart(self):
        with self.api(drop=True) as api, self.bridge(api) as bridge:
            self.assertEqual(scan(bridge.server_address), b"RETRY\n")
        self.assertEqual(self.state(), (8, 1))
        with self.api() as api, self.bridge(api) as bridge:
            self.assertEqual(scan(bridge.server_address), b"OK\n")
            self.assertEqual(scan(bridge.server_address, b"SCAN S7 A2 3\n"), b"CONFLICT\n")
        self.assertEqual(self.state(), (8, 1))

    def test_two_real_scans_and_an_invalid_quantity(self):
        with self.api() as api, self.bridge(api) as bridge:
            for event in (b"S7", b"S8"):
                self.assertEqual(scan(bridge.server_address, b"SCAN " + event + b" A2 2\n"), b"OK\n")
            self.assertEqual(scan(bridge.server_address, b"SCAN S9 A2 0\n"), b"INVALID\n")
            self.assertEqual(scan(bridge.server_address, b"SCAN S9 A2 9\n"), b"CONFLICT\n")
        self.assertEqual(self.state(), (6, 2))


if __name__ == "__main__":
    unittest.main(verbosity=2)
