"""Replay an HTTP gateway that preserves the API path prefix."""
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import urlopen


def handler(routes):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            code, body = routes(path)
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *_):
            pass

    return Handler


def request(host, path):
    try:
        response = urlopen(f"http://127.0.0.1:{host}{path}", timeout=2)
    except HTTPError as exc:
        response = exc
    with response:
        return response.code, json.load(response)


def start(stack, route):
    server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), handler(route)))
    runner = Thread(target=server.serve_forever, daemon=True)
    runner.start()
    stack.callback(runner.join)
    stack.callback(server.shutdown)
    return server.server_port


for prefix in ("", "/api"):
    with ExitStack() as stack:
        web = start(stack, lambda path: (200, {"service": "web", "path": path}))
        api = start(stack, lambda path: (
            200 if path in {prefix + "/", prefix + "/orders/42"} else 404,
            {"service": "api", "path": path},
        ))
        gateway = start(stack, lambda path: request(
            api if path == "/api" or path.startswith("/api/") else web, path))
        assert request(gateway, "/") == (200, {"service": "web", "path": "/"})
        assert request(gateway, "/apiculture")[1]["service"] == "web"
        for path in ("/api/", "/api/orders/42"):
            code, output = request(gateway, path)
            assert code == (200 if prefix else 404)
            assert output == {"service": "api", "path": path}
print("API received the full paths; mounting /api made both routes return 200.")
