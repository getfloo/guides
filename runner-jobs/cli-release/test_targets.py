import tempfile
from pathlib import Path
import unittest

from targets import ARM, X64, inspect_asset, per_pass, read_jobs, read_steps, scenario, totals


class TargetsTest(unittest.TestCase):
    def setUp(self):
        self.jobs = read_jobs()
        self.steps = read_steps()

    def test_job_windows_exclude_wait(self):
        rows = totals(self.jobs, self.steps)
        self.assertEqual(rows[ARM], dict(passes=6, wait=112, run=1186, tool=235, build=839))
        self.assertEqual(rows[X64], dict(passes=6, wait=65, run=786, tool=40, build=622))
        self.assertEqual(f"{per_pass(1186, 6):.6f}", "0.016472")
        self.assertEqual(f"{per_pass(786, 6):.6f}", "0.010917")

    def test_full_hits_with_retry(self):
        arm = totals(self.jobs, self.steps)[ARM]
        self.assertEqual(scenario(arm, 20, 0), 1071)
        self.assertEqual(scenario(arm, 20, 115), 1186)
        self.assertGreater(scenario(arm, 20, 116), arm["run"])
        self.assertLess(scenario(arm, 39, 0), arm["run"])
        self.assertGreater(scenario(arm, 40, 0), arm["run"])
        for bad in (True, -1, 1.5):
            with self.assertRaises(ValueError):
                scenario(arm, bad, 0)
            with self.assertRaises(ValueError):
                scenario(arm, 0, bad)

    def test_missing_or_repeated_step_record(self):
        for rows in (self.steps[:-1], self.steps[:-1] + [self.steps[0]]):
            with self.assertRaises(ValueError):
                totals(self.jobs, rows)

    def test_build_mode(self):
        self.steps[0]["mode"] = "unknown"
        with self.assertRaisesRegex(ValueError, "mode"):
            totals(self.jobs, self.steps)

    def test_out_of_order_or_missing(self):
        for change in (dict(tool_end=self.steps[0]["created"]), dict(build_start=""),
                       dict(upload_end="2027-01-01T00:00:00Z")):
            with self.assertRaises(ValueError):
                totals(self.jobs, [dict(self.steps[0], **change)] + self.steps[1:])

    def test_wrong_label_attempt_or_result(self):
        for change in (dict(label="arm64"), dict(attempt="2"), dict(result="cancelled")):
            with self.assertRaises(ValueError):
                totals([dict(self.jobs[0], **change)] + self.jobs[1:], self.steps)

    def test_wrong_machine_and_untrusted_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "floo-aarch64-unknown-linux-musl"
            for data in (b"", bytes(64), b"\x7fELF\x02\x01" + bytes(12) + b">" + bytes(45)):
                path.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "ELF64"):
                    inspect_asset(ARM, path)
            path.write_bytes(b"\x7fELF\x02\x01" + bytes(12) + b"\xb7" + bytes(45))
            with self.assertRaisesRegex(ValueError, "digest"):
                inspect_asset(ARM, path)


if __name__ == "__main__":
    unittest.main()
