"""Run the installed CLI against a loopback fixture that only reads local inventory."""
from http.server import HTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci-and-worker-credentials"))
from check import API, KEY, ROOT

COPY = "00000000-0000-4000-8000-000000000007"


def check_targets(statement, read):
    cli = shutil.which("floo")
    if cli is None:
        raise RuntimeError("Install the Floo CLI or omit --cli")
    seen = []

    class Inventory(API):
        def do_POST(self):
            if self.path != ROOT + "/db/query" or self.headers.get("Authorization") != "Bearer " + KEY:
                return self.reply(403, {})
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            copy_id = body.get("copy_id")
            if (body.get("sql") != statement or body.get("env") != "dev"
                    or copy_id not in (None, COPY)):
                return self.reply(400, {})
            # Never execute SQL supplied to the handler. Route a fixed SELECT only.
            value = int(read("review" if copy_id else "shop"))
            seen.append(copy_id)
            self.reply(200, {"columns": ["available"], "column_types": ["int4"],
                             "rows": [[value]], "row_count": 1, "duration_ms": 0,
                             "truncated": False})

    with TemporaryDirectory() as home, HTTPServer(("127.0.0.1", 0), Inventory) as server:
        server.calls = []
        url = f"http://127.0.0.1:{server.server_port}"
        env = dict(HOME=home, FLOO_CONFIG_DIR=home, FLOO_API_URL=url,
                   NO_PROXY="127.0.0.1", FLOO_NO_UPDATE_CHECK="1",
                   HTTPS_PROXY="http://127.0.0.1:1", HTTP_PROXY="http://127.0.0.1:1")
        Path(home, "config.json").write_text(json.dumps({"api_url": url, "api_key": KEY}))
        thread = Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        try:
            for flags, expected in [(["--env", "dev"], 6), (["--copy", COPY], 7)]:
                cmd = [cli, "db", "query", "--json", "--app", "shop", *flags, statement]
                result = subprocess.check_output(cmd, env=env, cwd=home, text=True, timeout=25)
                if json.loads(result)["data"]["rows"] != [[expected]]:
                    raise RuntimeError("wrong database result")
            if seen != [None, COPY]:
                raise RuntimeError("unexpected copy routing")
        finally:
            server.shutdown()
            thread.join()
    print("Local API: dev returned 6. The explicit copy ID returned 7.")
