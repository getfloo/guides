from http.server import BaseHTTPRequestHandler, HTTPServer
import os


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"blueprint replay")


host = os.environ.get("BIND_HOST", "0.0.0.0")
port = int(os.environ.get("PORT", "8000"))
with HTTPServer((host, port), Handler) as server:
    print(server.server_port, flush=True)
    server.serve_forever()
