"""Local WSGI middleware, reverse proxy and log receiver. All data is synthetic."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import tempfile
from threading import Thread
import unittest
from urllib.parse import urlsplit
from wsgiref.simple_server import make_server, WSGIRequestHandler

LOCAL = "127.0.0.1"


def post(port, target, body=b"", headers=None):
    with closing(HTTPConnection(LOCAL, port, timeout=4)) as conn:
        conn.request("POST", target, body, headers or {})
        response = conn.getresponse()
        return response.status, response.read()


@contextmanager
def running(server):
    with server:
        thread = Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def lookup(environ, start_response):
    data = environ["wsgi.input"].read(int(environ["CONTENT_LENGTH"]))
    if data.startswith(b"fail"):
        raise LookupError(data.decode())
    status = "403 Forbidden" if data.startswith(b"deny") else "200 OK"
    start_response(status, [("Content-Type", "text/plain")])
    return [b"fixture"]


def access_log(app, file, receiver):
    """Small buffered WSGI example. Build the event before either destination."""
    def middleware(environ, start_response):
        def respond(status, headers, exc_info=None):
            record = json.dumps({"event": "lookup", "status": int(status[:3])})
            with file.open("a", encoding="utf-8") as out:
                out.write(record + "\n")
            code, _ = post(receiver, "/events", record.encode())
            if code != 204:
                raise RuntimeError("local collector unavailable")
            return start_response(status, headers, exc_info)

        try:
            return app(environ, respond)
        except LookupError:
            respond("500 Internal Server Error", [("Content-Type", "text/plain")])
            return [b"lookup failed"]

    return middleware


def expected(statuses, *copies):
    rows = [{"event": "lookup", "status": s} for s in statuses]
    for lines in copies:
        if [json.loads(line) for line in lines] != rows:
            raise ValueError("missing, extra or unexpected event data")


class Quiet(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def stack():
    forwarded, history, server_log = [], [], []

    class Receiver(Quiet):
        def do_POST(self):
            forwarded.append(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(204)
            self.end_headers()

    class Access(WSGIRequestHandler):
        # Capture the web server's normal access line as a separate control.
        def log_message(self, fmt, *args):
            server_log.append(fmt % args)

    class Proxy(Quiet):
        def do_POST(self):
            path = urlsplit(self.path).path
            body = self.rfile.read(int(self.headers["Content-Length"]))
            if self.headers.get("X-Fixture-Reject"):
                code, result = 403, b"rejected"
            else:
                code, result = post(backend, self.path, body, {
                    "Cookie": self.headers.get("Cookie", ""),
                    "X-Request-ID": self.headers.get("X-Request-ID", ""),
                })
            history.append((path, code))
            self.send_response(code)
            self.end_headers()
            self.wfile.write(result)

    with tempfile.TemporaryDirectory() as root, running(HTTPServer((LOCAL, 0), Receiver)) as sink:
        file = Path(root) / "events"
        file.touch()
        app = access_log(lookup, file, sink)
        with running(make_server(LOCAL, 0, app, handler_class=Access)) as backend:
            with running(HTTPServer((LOCAL, 0), Proxy)) as port:
                yield port, file, forwarded, history, server_log


class Boundaries(unittest.TestCase):
    def test_both_destinations(self):
        with stack() as (port, file, forwarded, history, server_log):
            for prefix, status in [("", 200), ("deny", 403), ("fail", 500)]:
                result, body = post(port, "/lookup", (prefix + "fixture-body").encode(),
                                    {"Cookie": "id=fixture-cookie", "X-Request-ID": "fixture-id"})
                self.assertEqual(result, status)
                self.assertNotIn(b"fixture-body", body)
            expected([200, 403, 500], file.read_text().splitlines(), forwarded)
            self.assertEqual(history, [("/lookup", s) for s in (200, 403, 500)])
            self.assertEqual(len(server_log), 3)
            self.assertNotIn("fixture-", str(server_log))

    def test_unsafe_url_control(self):
        with stack() as (port, file, forwarded, history, server_log):
            post(port, "/lookup/fixture-path?name=fixture-query", b"fail-fixture-body")
            expected([500], file.read_text().splitlines(), forwarded)
            self.assertEqual(history, [("/lookup/fixture-path", 500)])
            self.assertIn("fixture-path", server_log[0])
            self.assertIn("fixture-query", server_log[0])

    def test_denial_before_app(self):
        with stack() as (port, file, forwarded, history, server_log):
            post(port, "/lookup/fixture-denied", headers={"X-Fixture-Reject": "1"})
            self.assertEqual(history, [("/lookup/fixture-denied", 403)])
            self.assertEqual(server_log, [])
            expected([], file.read_text().splitlines(), forwarded)

    def test_missing_forwarded_event_fails(self):
        with stack() as (port, file, forwarded, *_):
            post(port, "/lookup")
            expected([200], file.read_text().splitlines(), forwarded)
            with self.assertRaises(ValueError):
                expected([200], file.read_text().splitlines(), [])

    def test_extra_field_fails(self):
        with stack() as (port, file, forwarded, *_):
            post(port, "/lookup")
            altered = dict(json.loads(forwarded[0]), path="fixture-unexpected")
            with self.assertRaises(ValueError):
                expected([200], file.read_text().splitlines(), [json.dumps(altered)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
