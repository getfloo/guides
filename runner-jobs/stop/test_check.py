"""Offline checks with synthetic responses and a fake Docker client."""

import contextlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import cleanup
from check import compare, policy


class Costs(unittest.TestCase):
    def setUp(self):
        data = json.loads(Path(__file__).with_name("sample.json").read_text())
        self.cap, self.before, self.after = data["cap"], data["before"], data["after"]

    def output(self):
        return "\n".join(compare(self.cap, self.before, self.after))

    def test_latest_cost_once(self):
        output = self.output()
        self.assertIn("cancelled, reconcile billed time. Latest cost $0.00175", output)
        self.assertEqual(output.count("$"), 1)
        self.assertIn("cancelled, no recorded start. Latest cost unreported", output)

    def test_unresolved(self):
        output = self.output()
        self.assertIn("1 seen: queued, check org limit", output)
        self.assertIn("4 missing from latest snapshot", output)
        self.assertIn("5 first seen: running", output)
        self.assertNotIn("Example org limit", output)

    def test_no_reason_is_not_cancelled(self):
        self.after["jobs"][0]["waiting_reason"] = None
        self.assertIn("1 seen: queued, check GitHub", self.output())

    def test_unconfirmed_completion(self):
        self.after["jobs"][0]["status"] = "ended"
        self.assertIn("1 seen: confirm outcome", self.output())

    def test_modes_do_not_mask_a_running_job(self):
        for mode in ("alerts_only", "freeze_new_spend", "hard_stop", "other"):
            with self.subTest(mode=mode):
                self.cap["data"]["spend_cap_policy"] = mode
                self.assertIn("5 first seen: running", self.output())
        self.assertIn("unknown policy", policy(self.cap))
        self.cap["data"]["spend_cap_policy"] = "alerts_only"
        self.assertEqual(policy(self.cap), "alerts only")
        self.cap["data"]["spend_cap_cents"] = None
        self.assertIn("no positive limit", policy(self.cap))

    def test_reject_duplicate_ids(self):
        self.after["jobs"].append(self.after["jobs"][0])
        with self.assertRaises(ValueError):
            self.output()

    def test_reject_invalid_cost(self):
        self.after["jobs"][1]["cost_usd"] = -1
        with self.assertRaises(ValueError):
            self.output()


class Cleanup(unittest.TestCase):
    @patch.dict("os.environ", {}, clear=True)
    def test_remote_context_refused(self):
        with patch.object(cleanup, "docker", side_effect=["dev", "ssh://example.invalid"]) as cli:
            with self.assertRaises(SystemExit):
                cleanup.main()
            self.assertEqual(cli.call_count, 2)

    @patch.dict("os.environ", {}, clear=True)
    def test_interrupted_after_launch(self):
        name = "job-check-offline"
        answers = ["local", "unix:///example", "image", "", "", name, "", name,
                   InterruptedError(), name, name, name, name, "", ""]
        with patch.object(cleanup, "docker", side_effect=answers) as cli, \
             patch.object(cleanup.uuid, "uuid4") as uuid, \
             contextlib.redirect_stdout(io.StringIO()):
            uuid.return_value.hex = "offline"
            with self.assertRaises(InterruptedError):
                cleanup.main()
            commands = [call.args[2:] for call in cli.call_args_list]
            self.assertEqual(commands[-4:-2], [("container", "rm", "-f", name),
                                               ("volume", "rm", name)])
            self.assertEqual(commands[-2][:2], ("container", "ls"))
            self.assertEqual(commands[-1][:2], ("volume", "ls"))


if __name__ == "__main__":
    unittest.main()
