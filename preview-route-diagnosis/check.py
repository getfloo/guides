"""Distinguish two equal HTTP codes using a local synthetic lifecycle record."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

lifecycle = {"closed-preview": "expired", "live-preview": "active"}
routes = {"/live-preview/health": 200}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(routes.get(self.path, 404))
        self.end_headers()

    def log_message(self,*_):
        pass


def status(port,path):
    try:
        response=urlopen(f"http://127.0.0.1:{port}{path}",timeout=2)
    except HTTPError as error:
        response=error
    with response:
        return response.code


def diagnose(port, preview):
    assert status(port, f"/{preview}/orders") == 404
    if lifecycle.get(preview) == "expired":
        return "preview inactive"
    if lifecycle.get(preview) == "active" and status(port, f"/{preview}/health") == 200:
        return "live app route missing"
    return "unknown"


with ThreadingHTTPServer(("127.0.0.1",0), Handler) as server:
    runner=Thread(target=server.serve_forever,daemon=True)
    runner.start()
    try:
        assert diagnose(server.server_port, "closed-preview") == "preview inactive"
        assert diagnose(server.server_port, "live-preview") == "live app route missing"
        assert diagnose(server.server_port, "unknown") == "unknown"
    finally:
        server.shutdown()
        runner.join()
print("Identical 404 responses classified using lifecycle and a separate healthy route.")
