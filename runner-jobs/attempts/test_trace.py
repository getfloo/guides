from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from trace import attempts, fixture, load, replay, summarize


def job(number):
    status = "failure" if number == 1 else "success"
    return dict(run_id=9, head_sha="abc", id=number + 10, run_attempt=number,
                name="checks", conclusion=status, created_at="2026-01-01T11:00:00Z",
                started_at="2026-01-01T11:01:30Z", completed_at="2026-01-01T11:02:30Z",
                steps=[dict(name="test", started_at="2026-01-01T11:01:40Z",
                            completed_at="2026-01-01T11:02:28Z", conclusion=status)])


def read(*jobs):
    return attempts([dict(total_count=len(jobs), jobs=[j]) for j in jobs], "checks", "test")


class Traces(unittest.TestCase):
    def test_reversed_pages_and_phase_split(self):
        a, b = read(job(2), job(1))["attempts"]
        self.assertEqual(a["attempt"], 1)
        self.assertEqual(b["result"], "success")
        self.assertEqual([a[k] for k in ("pre_start_s", "before_test_s", "test_s", "after_test_s")],
                         [90, 10, 48, 2])

    def test_failure_parity(self):
        data = replay()
        for row in data.values():
            self.assertEqual(row["summary"]["runs"], 10)
            self.assertEqual(row["summary"]["retried_runs"], 1)
            self.assertEqual(row["summary"]["attempts"], 11)
            self.assertEqual(row["summary"]["final_passes"], 10)
            self.assertEqual([a["result"] for a in row["retry"]["attempts"]], ["failure", "success"])
        self.assertEqual(data["A"]["summary"]["usd_per_passing_run"], Decimal("0.090"))
        self.assertEqual(data["B"]["summary"]["usd_per_passing_run"], Decimal("0.088"))

    def test_no_passing_run(self):
        out = summarize([read(job(1))], {"11": "0.30"})
        self.assertEqual(out["total_usd"], Decimal("0.30"))
        self.assertIsNone(out["usd_per_passing_run"])

    def test_latest_only_and_missing_page(self):
        with self.assertRaises(ValueError):
            read(job(2))
        with self.assertRaises(ValueError):
            attempts([dict(total_count=2, jobs=[job(1)])], "checks", "test")

    def test_wrong_pair(self):
        for changes in (dict(id=11), dict(run_id=8), dict(head_sha="xyz"), dict(name="different"),
                        dict(run_attempt=3), dict(conclusion="cancelled"), dict(steps=[]),
                        dict(started_at="2026-01-01T11:01:41Z"), dict(completed_at=None)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                read(job(1), dict(job(2), **changes))

    def test_charges_must_match(self):
        for costs in ({}, {"11": 0, "12": None}, {"11": 0, "12": "-1"},
                      {"11": 0, "12": "NaN"}, {"11": 0, "12": 0, "13": 0}):
            with self.subTest(costs=costs), self.assertRaises(ValueError):
                summarize([read(job(1), job(2))], costs)
        self.assertNotIn("total_usd", summarize([read(job(1))]))

    def test_duplicate_key(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "costs.json"
            p.write_text('{"11":"1","11":"2"}')
            with self.assertRaises(ValueError):
                load(p)

    def test_no_double_count(self):
        runs, _ = fixture(1)
        with self.assertRaises(ValueError):
            summarize(runs + [runs[0]])


if __name__ == "__main__":
    unittest.main()
