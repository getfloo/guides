from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

urlopen = build_opener(ProxyHandler({})).open

class Ready(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(204)
        self.end_headers()

# Hold a port without listening so it cannot be reserved by another process.
with HTTPServer(("127.0.0.1", 0), Ready, bind_and_activate=False) as wrong:
    wrong.server_bind()
    try:
        urlopen(f"http://127.0.0.1:{wrong.server_port}/", timeout=3)
    except URLError as exc:
        assert isinstance(exc.reason, (ConnectionRefusedError, TimeoutError)), exc
    else:
        raise AssertionError("Expected a refused connection")

    with HTTPServer(("127.0.0.1", 0), Ready) as ready:
        thread = Thread(target=ready.serve_forever, daemon=True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{ready.server_port}/", timeout=3) as response:
                assert response.status == 204
        finally:
            ready.shutdown()
            thread.join()

print("PASS: wrong port fails the probe; listening port returns HTTP 204")
