"""Submit a job via loopback HTTP, process it in a separate worker, and read it back."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import Request, urlopen


def process(path):
    with sqlite3.connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT id, input FROM jobs WHERE result IS NULL ORDER BY id LIMIT 1").fetchone()
        if row:
            db.execute("UPDATE jobs SET result=? WHERE id=?", (row[1] * 2, row[0]))


def handler(path):
    class API(BaseHTTPRequestHandler):
        def reply(self, code, body):
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def do_POST(self):
            data = json.loads(
                self.rfile.read(int(self.headers["Content-Length"])))
            with sqlite3.connect(path) as db:
                job = db.execute("INSERT INTO jobs(input) VALUES (?)", (data["value"],)).lastrowid
            self.reply(202, {"id": job})

        def do_GET(self):
            with sqlite3.connect(path) as db:
                result, = db.execute("SELECT result FROM jobs WHERE id=?",
                                     (int(self.path.rsplit("/", 1)[1]),)).fetchone()
            self.reply(200, {"result": result})

        def log_message(self, *_):
            pass

    return API


if len(sys.argv) > 1:
    process(sys.argv[1])
else:
    with TemporaryDirectory() as temp:
        path = str(Path(temp) / "queue.db")
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE jobs (id INTEGER PRIMARY KEY, input INTEGER, result INTEGER)")
        with ThreadingHTTPServer(("127.0.0.1", 0), handler(path)) as server:
            t = Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}/jobs"
                req = Request(base, method="POST", data=b'{"value":21}',
                              headers={"Content-Type": "application/json"})
                with urlopen(req, timeout=2) as response:
                    assert response.status == 202
                    job = json.load(response)["id"]
                with urlopen(f"{base}/{job}", timeout=2) as response:
                    assert json.load(response) == {"result": None}
                subprocess.run([sys.executable, __file__, path], check=True, timeout=5)
                with urlopen(f"{base}/{job}", timeout=2) as response:
                    assert json.load(response) == {"result": 42}
            finally:
                server.shutdown()
                t.join()
        print("HTTP accepted job 1, a separate worker ran it, and HTTP returned result 42.")
