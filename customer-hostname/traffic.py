"""Compare a reused connection with new connections after a synthetic route change."""
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import socket
from threading import Thread
from time import monotonic_ns


@contextmanager
def origin(label):
    class Marker(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            self.send_response(200)
            self.send_header("X-Origin", label)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Marker) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        try:
            yield server.server_address
        finally:
            server.shutdown()
            thread.join()


class Client(HTTPConnection):
    """Read the current destination only when opening a socket."""
    def __init__(self, route):
        super().__init__("reports.example.test", timeout=3)
        self.route = route
        self.connections = 0

    def connect(self):
        self.sock = socket.create_connection(self.route["target"], timeout=self.timeout)
        self.connections += 1

    def read_origin(self):
        self.request("GET", "/status")
        with self.getresponse() as reply:
            reply.read()
            marker = reply.getheader("X-Origin")
            if reply.status != 200 or marker not in {"A", "B"}:
                raise RuntimeError("missing origin evidence")
            return marker


def main():
    with origin("A") as old, origin("B") as new:
        route = {"target": old}
        reused, fresh = Client(route), Client(route)
        try:
            if reused.read_origin() != "A":
                raise RuntimeError("expected initial connection to A")
            route["target"] = new
            start = monotonic_ns()
            samples = []
            for _ in range(3):
                for name, client in (("fresh", fresh), ("reused", reused)):
                    marker = client.read_origin()
                    samples.append((name, marker, monotonic_ns() - start))
                fresh.close()
            assert [row[1] for row in samples if row[0] == "fresh"] == ["B"] * 3
            assert [row[1] for row in samples if row[0] == "reused"] == ["A"] * 3
            assert (fresh.connections, reused.connections) == (3, 1)
            print("Fresh: BBB. Reused: AAA. Old origin still in use at the last sample.")
            print("Last local A response (ns since route change):", samples[-1][2])
            reused.close()
            if reused.read_origin() != "B" or reused.connections != 2:
                raise RuntimeError("expected reconnect to B")
            print("Forced reconnect: B. Natural drain time unknown.")
        finally:
            fresh.close()
            reused.close()


if __name__ == "__main__":
    main()
