"""Verify a local deployment revision rollback preserves database reads and writes."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

with TemporaryDirectory() as temp:
    dbpath = Path(temp) / "shared.db"
    with sqlite3.connect(dbpath) as db:
        db.execute("CREATE TABLE notes (body TEXT)")
    revision = {"name": "good"}

    class Service(BaseHTTPRequestHandler):
        def do_GET(self):
            if revision["name"] == "bad":
                self.send_response(500)
                self.end_headers()
                return
            with sqlite3.connect(dbpath) as db:
                values = db.execute("SELECT body FROM notes ORDER BY rowid").fetchall()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(",".join(value for value, in values).encode())

        def do_POST(self):
            value = self.rfile.read(int(self.headers["Content-Length"])).decode()
            with sqlite3.connect(dbpath) as db:
                db.execute("INSERT INTO notes VALUES (?)", (value,))
            self.send_response(201)
            self.end_headers()

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1",0), Service) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            with urlopen(Request(url, data=b"before failure"), timeout=2) as r:
                assert r.status == 201
            revision["name"] = "bad"
            try:
                urlopen(url, timeout=2)
            except HTTPError as e:
                assert e.code == 500
                e.close()
            else:
                raise AssertionError("broken release did not reproduce")
            revision["name"] = "good"
            with urlopen(url, timeout=2) as r:
                assert r.read() == b"before failure"
            with urlopen(Request(url, data=b"after rollback"), timeout=2) as r:
                assert r.status == 201
            with urlopen(url, timeout=2) as r:
                assert r.read() == b"before failure,after rollback"
        finally:
            server.shutdown()
            thread.join()
print("Broken release returned 500; prior revision resumed reads and writes against the same data.")
