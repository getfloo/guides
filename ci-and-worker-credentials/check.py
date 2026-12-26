"""Observe the installed Floo CLI against a synthetic loopback API, with a clean home."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.parse import parse_qs, urlsplit

APP = "00000000-0000-0000-0000-000000000001"
WORKER = "00000000-0000-0000-0000-000000000002"
WEB = "00000000-0000-0000-0000-000000000003"
ROOT = "/v1/apps/" + APP
KEY = "floo_synthetic_cli_fixture"
VALUE = "synthetic-payout-v2"
STAMP = "2026-01-01T00:00:00Z"


class API(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, data=None):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if data is not None:
            self.wfile.write(json.dumps(data).encode())

    def dispatch(self):
        url = urlsplit(self.path)
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        path = url.path
        self.server.calls.append((self.command, path, parse_qs(url.query), body))
        if self.headers.get("Authorization") != "Bearer " + KEY:
            return self.reply(401, {"detail": {"code": "UNAUTHORIZED", "message": "Fixture only"}})
        if path == "/v1/auth/whoami":
            return self.reply(200, {"email": "builder@example.invalid"})
        if path == "/v1/apps":
            return self.reply(200, {"apps": [{"name": "shop", "id": APP}]})
        if path == ROOT + "/services":
            return self.reply(200, {"services": [{"name": "web", "id": WEB},
                                                  {"name": "payouts", "id": WORKER}]})
        if path == ROOT + "/restart/preflight" and self.server.read_only:
            return self.reply(403, {"detail": {"code": "INSUFFICIENT_KEY_SCOPE",
                                               "message": "Write scope required."}})
        if path == ROOT + "/restart/preflight" and not self.server.busy:
            return self.reply(204)
        if path == ROOT + "/env":
            return self.reply(200, dict(id="fixture", app_id=APP, env_id="fixture-env", masked_value="****",
                                        service_id=body.get("service_id"), key=body["key"],
                                        is_secret=True, created_at=STAMP, updated_at=STAMP))
        if path == ROOT + "/restart" and self.server.ready:
            return self.reply(200, {"id": "fixture", "status": "live",
                                    "url": "https://example.invalid", "build_logs": ""})
        if path in (ROOT + "/restart", ROOT + "/restart/preflight"):
            return self.reply(409, {"detail": {"code": "DEPLOY_IN_PROGRESS",
                                               "message": "A deploy is already in progress."}})
        self.reply(404)

    do_GET = do_POST = dispatch


class LocalCLI(unittest.TestCase):
    def setUp(self):
        self.cli = shutil.which("floo")
        self.assertIsNotNone(self.cli, "Install the Floo CLI first")
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        server = HTTPServer(("127.0.0.1", 0), API)
        server.calls = []
        server.busy = server.ready = server.read_only = False
        thread = Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"
        self.server = server
        self.config = self.home / "config.json"
        self.env = dict(HOME=tmp.name, FLOO_CONFIG_DIR=tmp.name, FLOO_API_URL=url,
                        FLOO_NO_UPDATE_CHECK="1", NO_PROXY="127.0.0.1",
                        HTTPS_PROXY="http://127.0.0.1:1", HTTP_PROXY="http://127.0.0.1:1")
        self.config.write_text(json.dumps({"api_url": url}))

    def command(self, *args, stdin="", ok=False):
        result = subprocess.run([self.cli, "--json", *args], input=stdin, env=self.env,
                                cwd=self.home, capture_output=True, text=True, timeout=15)
        self.assertNotIn(VALUE, result.stdout + result.stderr)
        self.assertEqual(result.returncode == 0, ok, result.stdout)
        return json.loads(result.stdout)

    def login(self):
        self.command("auth", "login", "--api-key", KEY, ok=True)
        self.assertEqual(json.loads(self.config.read_text())["api_key"], KEY)
        self.assertEqual(self.server.calls, [("GET", "/v1/auth/whoami", {}, {})])
        self.server.calls.clear()


class Identity(LocalCLI):
    def test_job_identity_alone(self):
        self.env.update(GITHUB_TOKEN="fixture-job",
                        ACTIONS_ID_TOKEN_REQUEST_URL=self.env["FLOO_API_URL"] + "/oidc",
                        ACTIONS_ID_TOKEN_REQUEST_TOKEN="fixture-oidc")
        result = self.command("auth", "whoami")
        self.assertEqual(result["error"]["code"], "NOT_AUTHENTICATED")
        self.assertEqual(self.server.calls, [])

    def test_supplied_key_persists_across_commands(self):
        self.login()
        self.command("auth", "whoami", ok=True)
        self.assertEqual(self.server.calls, [("GET", "/v1/auth/whoami", {}, {})])

    def test_signed_in_but_no_write_scope(self):
        self.login()
        self.server.read_only = True
        result = self.command("env", "set", "PAYOUT_KEY", "--secret", "--stdin", "--app", "shop",
                              "--service", "payouts", "--env", "dev", "--restart", stdin=VALUE)
        self.assertEqual(result["error"]["code"], "INSUFFICIENT_KEY_SCOPE")
        self.assertFalse(any(method == "POST" for method, *_ in self.server.calls))


class Rotation(LocalCLI):
    def rotate(self, env):
        self.login()
        return self.command("env", "set", "PAYOUT_KEY", "--secret", "--stdin", "--app", "shop",
                            "--service", "payouts", "--env", env, "--restart", stdin=VALUE + "\n")

    def test_refused_before_save(self):
        self.server.busy = True
        result = self.rotate("dev")
        self.assertEqual(result["error"]["code"], "DEPLOY_IN_PROGRESS")
        self.assertEqual(result["data"]["env_update_state"], "not_started")
        self.assertEqual(result["data"]["restart_state"], "not_started")
        self.assertEqual(self.server.calls[-1], ("GET", ROOT + "/restart/preflight",
                                                 {"services": ["payouts"]}, {}))
        self.assertFalse(any(method == "POST" for method, *_ in self.server.calls))

    def test_saved_but_restart_refused(self):
        result = self.rotate("dev")
        self.assertEqual(result["error"]["code"], "DEPLOY_IN_PROGRESS")
        self.assertEqual(result["data"]["env_update_state"], "complete")
        self.assertEqual(result["data"]["restart_state"], "not_started")
        self.assertEqual([call for call in self.server.calls if call[0] == "POST"], [
            ("POST", ROOT + "/env", {"env": ["dev"]}, {
                "service_id": WORKER, "key": "PAYOUT_KEY", "value": VALUE, "is_secret": True}),
            ("POST", ROOT + "/restart", {}, {"services": ["payouts"]}),
        ])

        # Once the conflicting operation finishes, retry only the restart.
        self.server.calls.clear()
        self.server.ready = True
        self.command("deploy", "--restart", "--app", "shop", "--service", "payouts", ok=True)
        self.assertEqual([call for call in self.server.calls if call[0] == "POST"], [
            ("POST", ROOT + "/restart", {}, {"services": ["payouts"]}),
        ])

    def test_prod_save_only(self):
        self.login()
        result = self.command("env", "set", "PAYOUT_KEY", "--secret", "--stdin", "--app", "shop",
                              "--service", "payouts", "--env", "prod", stdin=VALUE, ok=True)
        self.assertEqual(result["data"]["service_id"], WORKER)
        self.assertEqual([call for call in self.server.calls if call[0] == "POST"], [
            ("POST", ROOT + "/env", {"env": ["prod"]}, {
                "service_id": WORKER, "key": "PAYOUT_KEY", "value": VALUE, "is_secret": True}),
        ])

    def test_prod_restart_refused_before_request(self):
        result = self.rotate("prod")
        self.assertEqual(result["error"]["code"], "INVALID_ARGUMENTS")
        self.assertEqual(self.server.calls, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
