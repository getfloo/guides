"""Probe health while a synthetic initialization step is incomplete."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from urllib.error import HTTPError
from urllib.request import urlopen

work_can_finish = Event()
work_done = Event()


def initialize():
    assert work_can_finish.wait(timeout=5), "test did not release the startup job"
    work_done.set()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/legacy/ready":
            code = 200 if work_done.is_set() else 503
        elif self.path == "/ready":
            code = 200  # The web service can serve before a derived index refreshes.
        else:
            code = 200 if work_done.is_set() else 503
        self.send_response(code)
        self.end_headers()

    def log_message(self, *_):
        pass


def request(port, path):
    try:
        response = urlopen(f"http://127.0.0.1:{port}{path}", timeout=2)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status


with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
    web = Thread(target=server.serve_forever, daemon=True)
    job = Thread(target=initialize, daemon=True)
    web.start()
    job.start()
    try:
        port = server.server_port
        assert request(port, "/legacy/ready") == 503
        assert request(port, "/ready") == 200
        assert request(port, "/reports/latest") == 503
        work_can_finish.set()
        assert work_done.wait(timeout=2)
        assert request(port, "/reports/latest") == 200
    finally:
        work_can_finish.set()
        server.shutdown()
        web.join()
        job.join()
print("General requests were ready during initialization; the dependent report waited.")
