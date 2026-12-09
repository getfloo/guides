"""Measure local synthetic artifact time-to-first-body-byte and transfer separately."""
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from time import perf_counter
from urllib.request import urlopen

payload = b"synthetic CSV row\n" * 16384


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self,*_):
        pass


with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
    runner=Thread(target=server.serve_forever,daemon=True)
    runner.start()
    try:
        for _ in range(5):
            start=perf_counter()
            with urlopen(f"http://127.0.0.1:{server.server_port}/dataset",timeout=3) as reply:
                first=reply.read(1)
                received_at=perf_counter()
                remaining=reply.read()
                finished=perf_counter()
            assert len(first+remaining) == len(payload)
            assert sha256(first+remaining).digest() == sha256(payload).digest()
            print(f"bytes={len(payload)} first_body_ms={(received_at-start)*1000:.3f} "
                  f"remainder_ms={(finished-received_at)*1000:.3f}")
    finally:
        server.shutdown()
        runner.join()
