"""Compare build metadata from a loopback HTTP service with an expected release SHA."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
from urllib.request import urlopen

expected = "a" * 40
exposed = {"sha": "b" * 40}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"release_sha": exposed["sha"]}).encode())

    def log_message(self, *_):
        pass


def matches(expected_sha, port):
    with urlopen(f"http://127.0.0.1:{port}/build-info", timeout=2) as response:
        return json.load(response)["release_sha"] == expected_sha


with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        assert not matches(expected, server.server_port)
        exposed["sha"] = expected
        assert matches(expected, server.server_port)
    finally:
        server.shutdown()
        worker.join()
print("HTTP 200 with wrong SHA failed verification; expected SHA passed.")
