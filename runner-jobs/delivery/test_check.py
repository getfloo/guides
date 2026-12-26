import json
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
import unittest
from unittest.mock import Mock

from check import decide, sample


class TestDelivery(unittest.TestCase):
    def setUp(self):
        self.target, self.state, self.reply = sample()
        self.read = Mock(return_value=self.state)
        self.smoke = Mock(return_value=self.reply)

    def verify(self):
        return decide(self.target, self.read, self.smoke)

    def test_before_and_after(self):
        result = self.verify()
        self.assertEqual(result["decision"], "pass")
        self.assertEqual(self.read.call_count, 2)
        self.assertEqual(result["before"], result["after"])
        self.assertEqual(result["cents"], 700)

    def test_missing_target(self):
        for key in self.target:
            with self.subTest(key=key):
                result = decide({k: v for k, v in self.target.items() if k != key},
                                self.read, self.smoke)
                self.assertEqual(result["decision"], "invalid target")
        self.read.assert_not_called()

    def test_missing_observation(self):
        for key in set(self.state) - {"sha"}:
            with self.subTest(key=key):
                self.read.return_value = {k: v for k, v in self.state.items() if k != key}
                self.assertEqual(self.verify()["decision"], "hold before " + key)
        self.smoke.assert_not_called()

    def test_wrong_job_or_deploy(self):
        for key, value in [("job_result", "cancelled"), ("test_step", "skipped"),
                           ("job_sha", "b"*40), ("deploy_sha", "b"*40),
                           ("deploy", "dev-40"), ("env", "prod"), ("app", "other"),
                           ("repo", "fork/shop"), ("attempt", True),
                           ("job_status", "in_progress"), ("deploy_status", "failed"),
                           ("deploy_status", "building"), ("deploy_status", "superseded")]:
            with self.subTest(key=key, value=value):
                self.read.return_value = dict(self.state, **{key: value})
                self.assertEqual(self.verify()["decision"], "hold before " + key)
        self.smoke.assert_not_called()

    def test_new_push_retry_or_replacement_during_request(self):
        for key, value in [("branch_head", "c"*40), ("attempt", 2), ("deploy", "dev-42")]:
            self.read.side_effect = [self.state, dict(self.state, **{key: value})]
            self.assertEqual(self.verify()["decision"], "hold after " + key)

    def test_timeout_and_missing_final_read(self):
        self.smoke.side_effect = TimeoutError()
        self.assertEqual(self.verify()["decision"], "observation unavailable")
        self.smoke.side_effect = None
        self.read.side_effect = [self.state]
        self.assertEqual(self.verify()["decision"], "observation unavailable")

    def test_local_http(self):
        class Quote(BaseHTTPRequestHandler):
            def do_GET(self):
                status, body = self.server.response
                self.send_response(status if self.path == "/quote?units=2" else 404)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Quote) as server:
            def request():
                conn = HTTPConnection(*server.server_address, timeout=3)
                try:
                    conn.request("GET", "/quote?units=2")
                    res = conn.getresponse()
                    return res.status, json.loads(res.read())
                finally:
                    conn.close()

            thread = Thread(target=server.serve_forever, args=(0.05,))
            thread.start()
            try:
                good = json.dumps(self.reply[1]).encode()
                stale = json.dumps(dict(self.reply[1], sha="b"*40)).encode()
                wrong = json.dumps(dict(self.reply[1], cents=701)).encode()
                for code, body, decision in [(200, good, "pass"), (200, stale, "hold served_sha"),
                                             (200, wrong, "hold total"), (403, good, "hold response"),
                                             (302, good, "hold response"), (500, good, "hold response"),
                                             (200, b"invalid", "observation unavailable")]:
                    with self.subTest(code=code, decision=decision):
                        server.response = code, body
                        self.assertEqual(decide(self.target, self.read, request)["decision"], decision)
            finally:
                server.shutdown()
                thread.join()

    def test_exit_codes_and_retained_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            for case, reason in [("healthy", "pass"), ("failed", "hold before deploy_status"),
                                 ("wrong-build", "hold served_sha"), ("bad-quote", "hold total"),
                                 ("new-push", "hold after branch_head")]:
                receipt = Path(folder, case)
                cmd = [sys.executable, "-B", Path(__file__).with_name("check.py"), case, receipt]
                run = subprocess.run(cmd, capture_output=True)
                self.assertEqual(run.returncode, int(reason != "pass"))
                saved = receipt.read_bytes()
                audit = json.loads(saved)
                self.assertEqual(audit["decision"], reason)
                self.assertEqual(audit["target"], self.target)
                self.assertTrue(audit["at"])
                self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
                self.assertEqual(receipt.read_bytes(), saved)


if __name__ == "__main__":
    unittest.main()
