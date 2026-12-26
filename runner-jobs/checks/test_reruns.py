"""Replay six public getfloo/floo-cli attempts. No network or workflow dispatch."""
from decimal import Decimal
import json
from pathlib import Path
import unittest

from check import attempt, timestamp

DATA = {(r["id"], r["run_attempt"]): (r, p)
        for r, p in json.loads(Path(__file__).with_name("reruns.json").read_text())}
RATES = {"floo-4vcpu-8gib-ubuntu-2404": Decimal("0.005"),
         "floo-2vcpu-4gib-ubuntu-2404": Decimal("0.0025")}


def verify(run, number, names):
    meta, page = DATA[run, number]
    return attempt([page], run, number, meta["head_sha"], names, meta["run_started_at"])


class PublicReruns(unittest.TestCase):
    def carried_job(self, run, name, fresh, seconds):
        first, second = (DATA[run, n] for n in (1, 2))
        self.assertEqual(first[0]["head_sha"], second[0]["head_sha"])
        old, new = (next(j for j in page["jobs"] if j["name"] == name)
                    for _, page in (first, second))
        self.assertNotEqual(old["id"], new["id"])
        for field in ("started_at", "completed_at", "conclusion"):
            self.assertEqual(old[field], new[field])
        start, end = timestamp(new["started_at"]), timestamp(new["completed_at"])
        self.assertEqual((end - start).total_seconds(), seconds)
        self.assertLess(end, timestamp(second[0]["run_started_at"]))
        self.assertEqual(len(verify(run, 2, [fresh])), 1)
        with self.assertRaisesRegex(ValueError, "before this attempt"):
            verify(run, 2, [name, fresh])
        print(f"{run} hold: {name} {old['id']} -> {new['id']} repeats {seconds}s")

    def test_summary_without_retest(self):
        self.carried_job(48886038397, "test", "pr-check", 146)

    def test_publish_without_rebuild(self):
        self.carried_job(47058188466, "build", "publish", 15)

    def test_full_retry_cost(self):
        run = 48943108762
        names = ["test", "pr-check"]
        with self.assertRaisesRegex(ValueError, "did not finish successfully"):
            verify(run, 1, names)
        self.assertEqual(verify(run, 2, names), [150538462587, 150539162606])
        self.assertEqual(DATA[run, 1][0]["head_sha"], DATA[run, 2][0]["head_sha"])
        costs = []
        for number, result in ((1, "failure"), (2, "success")):
            meta, page = DATA[run, number]
            selected = [j for j in page["jobs"] if j["name"] in names]
            self.assertCountEqual([j["name"] for j in selected], names)
            weighted_seconds = Decimal(0)
            for job in selected:
                self.assertEqual(job["conclusion"], result)
                start, end = timestamp(job["started_at"]), timestamp(job["completed_at"])
                self.assertLessEqual(timestamp(meta["run_started_at"]), start)
                self.assertLessEqual(timestamp(job["created_at"]), start)
                self.assertLess(start, end)
                label, = job["labels"]
                weighted_seconds += Decimal((end - start).total_seconds()) * RATES[label]
            costs.append(weighted_seconds / 60)
        self.assertEqual(costs, [Decimal("0.05525"), Decimal("0.011375")])
        print(f"{run} one pass: {costs[0]:.6f} + {costs[1]:.6f} = {sum(costs):.6f} modeled credits")


if __name__ == "__main__":
    unittest.main()
