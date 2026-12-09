import os
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'ready\n')


port = int(os.environ.get("FIXED_PORT", os.environ["PORT"]))
address = os.environ.get("BIND", "0.0.0.0")
httpd = HTTPServer((address, port), Handler)
print(f"listening on {address}:{port}", flush=True)
httpd.serve_forever()
