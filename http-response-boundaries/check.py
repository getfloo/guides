"""Local HTTP origin, reverse proxy and client. No public listener or hosted app."""
import argparse
from contextlib import closing, contextmanager
from http.client import HTTPConnection, IncompleteRead
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from time import monotonic, sleep
import unittest

CSV = b"order,total\n42,91\n"
REPORT_DELAY = 0.3
FIRST = b"data: one\n\n"


class Quiet(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def start(self, code, kind, length=None):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.end_headers()


class Origin(Quiet):
    def do_GET(self):
        if self.path in ("/report", "/late", "/cut"):
            sleep(REPORT_DELAY if self.path == "/report" else 0.3)
            try:
                self.start(200, "text/csv", len(CSV))
                self.wfile.write(CSV)
            except (BrokenPipeError, ConnectionResetError):
                pass  # The short proxy deadline already closed the connection.
            return

        self.start(200, "text/event-stream")
        if self.path in ("/idle", "/cancel"):
            self.wfile.write(FIRST)
            self.wfile.flush()
            # No more tokens. Require the proxy to release the origin socket.
            self.connection.settimeout(5)
            if self.connection.recv(1) == b"":
                self.server.stopped.set()
            return

        for i, token in enumerate((b"one", b"two", b"done")):
            if i:
                sleep(1)
            self.wfile.write(b"data: " + token + b"\n")
            self.wfile.flush()
            if self.path == "/unfinished" and token == b"done":
                return  # missing blank line, no final event
            self.wfile.write(b"\n")
            self.wfile.flush()


class Proxy(Quiet):
    def do_GET(self):
        wait = 0.1 if self.path == "/late" else 300
        if self.path in ("/idle", "/cancel"):
            wait = 0.25 if self.path == "/idle" else 4
        with closing(HTTPConnection(*self.server.origin, timeout=wait)) as conn:
            conn.request("GET", self.path)
            try:
                response = conn.getresponse()
            except TimeoutError:
                self.start(504, "text/plain", 0)
                return
            with response:
                self.start(response.status, response.getheader("Content-Type"),
                           response.getheader("Content-Length"))
                if self.path in ("/idle", "/cancel"):
                    self.wfile.write(response.read(len(FIRST)))
                    self.wfile.flush()
                    if self.path == "/idle":
                        try:
                            response.read(1)
                        except TimeoutError:
                            # Already sent 200. End the incomplete stream.
                            self.server.interrupted.set()
                    else:
                        # This synthetic GET has no body or pipelined requests.
                        self.connection.settimeout(3)
                        if self.connection.recv(1) == b"":
                            self.server.interrupted.set()
                elif self.path == "/cut":
                    self.wfile.write(response.read(5))
                elif self.path == "/buffer":
                    self.wfile.write(response.read())
                else:
                    while chunk := response.read1(4096):
                        self.wfile.write(chunk)
                        self.wfile.flush()


@contextmanager
def serve(handler, origin=None, *, stopped=None, interrupted=None):
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        server.origin = origin
        server.stopped = stopped
        server.interrupted = interrupted
        thread = Thread(target=server.serve_forever, args=(0.025,))
        thread.start()
        try:
            yield server.server_address
        finally:
            server.shutdown()
            thread.join()


class LocalHTTP(unittest.TestCase):
    def setUp(self):
        self.stopped, self.interrupted = Event(), Event()
        origin = self.enterContext(serve(Origin, stopped=self.stopped))
        address = self.enterContext(serve(Proxy, origin, interrupted=self.interrupted))
        self.client = self.enterContext(closing(HTTPConnection(*address, timeout=310)))

    def get(self, path):
        self.start = monotonic()
        self.client.request("GET", path)
        return self.enterContext(self.client.getresponse())


class Report(LocalHTTP):
    def test_complete(self):
        response = self.get("/report")
        headers = monotonic() - self.start
        self.assertEqual(response.status, 200)
        self.assertEqual(response.read(), CSV)
        elapsed = monotonic() - self.start
        print(f"report headers {headers:.3f}s, complete {elapsed:.3f}s", flush=True)
        self.assertGreaterEqual(headers, REPORT_DELAY)
        self.assertLess(elapsed, 300)

    def test_proxy_times_out_before_headers(self):
        self.assertEqual(self.get("/late").status, 504)

    def test_truncated_success(self):
        response = self.get("/cut")
        self.assertEqual(response.status, 200)
        with self.assertRaises(IncompleteRead) as cut:
            response.read()
        self.assertEqual(cut.exception.partial, CSV[:5])


class Stream(LocalHTTP):
    def observe(self, path):
        response = self.get(path)
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader("Content-Type"), "text/event-stream")
        events = []
        token = None
        # This origin emits single-line data fields with LF separators.
        for line in response:
            if line.startswith(b"data: "):
                token = line[6:].strip()
            elif line == b"\n" and token is not None:
                events.append((token, monotonic() - self.start))
                token = None
        print(path, [(s.decode(), round(t, 3)) for s, t in events], flush=True)
        return events

    def test_live(self):
        events = self.observe("/live")
        self.assertEqual([s for s, _ in events], [b"one", b"two", b"done"])
        self.assertLess(events[0][1], 1)
        for a, b in zip(events, events[1:]):
            self.assertGreater(b[1] - a[1], 0.5)

    def test_buffered(self):
        events = self.observe("/buffer")
        self.assertEqual([s for s, _ in events], [b"one", b"two", b"done"])
        self.assertGreaterEqual(events[0][1], 2)
        self.assertLess(events[-1][1] - events[0][1], 0.5)

    def test_idle_after_headers(self):
        events = self.observe("/idle")
        self.assertEqual([s for s, _ in events], [b"one"])
        self.assertTrue(self.interrupted.is_set(), "expected a proxy read timeout")
        self.assertTrue(self.stopped.wait(2), "origin connection still open")

    def test_cancel_after_first_event(self):
        response = self.get("/cancel")
        self.assertEqual(response.status, 200)
        self.assertEqual(response.read(len(FIRST)), FIRST)
        response.close()
        self.client.close()
        self.assertTrue(self.interrupted.wait(2), "proxy missed the client close")
        self.assertTrue(self.stopped.wait(2), "origin connection still open")

    def test_unfinished(self):
        events = self.observe("/unfinished")
        self.assertEqual([s for s, _ in events], [b"one", b"two"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=["report", "stream"])
    parser.add_argument("--full", action="store_true", help="wait 240s for the complete report")
    args = parser.parse_args()
    if args.full:
        if args.case != "report":
            parser.error("--full requires report")
        REPORT_DELAY = 240
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Report if args.case == "report" else Stream)
    raise SystemExit(0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)
