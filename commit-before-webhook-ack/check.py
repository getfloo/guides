"""Replay the same webhook after the first HTTP response disappears."""
from http import client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread

with TemporaryDirectory() as temp:
    path = Path(temp) / "webhooks.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE receipts (id TEXT PRIMARY KEY, cents INT)")
        db.execute("CREATE TABLE ledger (event TEXT PRIMARY KEY, cents INT)")

    class API(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            event = json.loads(body)
            with sqlite3.connect(path) as db:
                applied = db.execute("INSERT INTO receipts VALUES (?, ?) ON CONFLICT DO NOTHING",
                                     (event["id"], event["cents"])).rowcount
                if applied:
                    db.execute("INSERT INTO ledger VALUES (?,?)", (event["id"], event["cents"]))
            if applied:
                self.close_connection = True
                return  # Test-only stand-in for a disconnect after commit.
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_):
            pass

    def send_again(port):
        connection = client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            connection.request("POST", "/", body=b'{"id":"synthetic-1","cents":250}',
                               headers={"Content-Type": "application/json"})
            return connection.getresponse().status
        finally:
            connection.close()

    with ThreadingHTTPServer(("127.0.0.1", 0), API) as server:
        runner = Thread(target=server.serve_forever, daemon=True)
        runner.start()
        try:
            try:
                send_again(server.server_port)
            except client.RemoteDisconnected:
                pass
            else:
                raise AssertionError("first response was not dropped")
            assert send_again(server.server_port) == 200
            with sqlite3.connect(path) as db:
                assert db.execute("SELECT * FROM ledger").fetchall() == [("synthetic-1", 250)]
        finally:
            server.shutdown()
            runner.join()
print("First response lost after commit; retry got 200; one 250-cent ledger row.")
