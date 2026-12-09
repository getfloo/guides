"""Serve a dashboard from the same local Postgres table a synthetic job updates."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.request import urlopen
import subprocess
import time
from uuid import uuid4

name = "floo-nightly-sync-" + uuid4().hex[:10]


def command(*args):
    return subprocess.check_output(args, text=True, timeout=30).strip()


def query(sql):
    return command("docker", "exec", name, "psql", "-XqAt", "-v", "ON_ERROR_STOP=1", "-U",
                   "postgres", "-c", sql)


command("docker", "run", "--rm", "-d", "--network", "none", "--name", name,
        "-e", "POSTGRES_HOST_AUTH_METHOD=trust", "postgres:17-alpine")
try:
    for _ in range(30):
        if subprocess.run(["docker","exec",name,"pg_isready","-q","-h","127.0.0.1"],
                          timeout=5).returncode == 0:
            break
        time.sleep(0.5)
    query("CREATE TABLE totals (date DATE PRIMARY KEY, quantity INT)")
    query("INSERT INTO totals VALUES ('2026-07-02', 2)")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            amount = query("SELECT quantity FROM totals ORDER BY date DESC LIMIT 1")
            self.send_response(200)
            self.end_headers()
            self.wfile.write(amount.encode())

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            with urlopen(url, timeout=5) as response:
                assert response.read() == b"2"
            query("INSERT INTO totals VALUES ('2026-07-03', 7) "
                  "ON CONFLICT(date) DO UPDATE SET quantity=excluded.quantity")
            with urlopen(url, timeout=5) as response:
                assert response.read() == b"7"
        finally:
            server.shutdown()
            thread.join()
finally:
    subprocess.run(["docker","rm","-fv",name], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=15)
print("Dashboard showed yesterday’s 2, then today’s 7 from the dataset its job updated.")
