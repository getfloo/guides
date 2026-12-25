import unittest

from check import attempt, label

A = "floo-2vcpu-4gib-ubuntu-2404"
B = "floo-main-2vcpu-4gib-ubuntu-2404"
LABELS = {"data": {"labels": [A, B]}}
SHA = "a" * 40
UNIT = dict(id=101, name="unit", run_id=17, run_attempt=2, head_sha=SHA,
            status="completed", conclusion="success")
WEB = dict(UNIT, id=102, name="web")


def pages(*jobs):
    return [{"total_count": len(jobs), "jobs": [j]} for j in jobs]


def check(data):
    return attempt(data, 17, 2, SHA, ["unit", "web"])


class Inputs(unittest.TestCase):
    def test_supported(self):
        self.assertEqual(label(LABELS, [A]), A)
        self.assertEqual(label(LABELS, ["Self-Hosted", "Linux", "x64", B.upper()]), B)

    def test_wrong_label_set(self):
        for labels in ([A, B], ["ubuntu-latest", A], [B, "gpu"], ["x64"], [],
                       ["floo-main-2vcpu-ubuntu-2404"], ["${{ matrix.label }}"]):
            with self.subTest(labels=labels), self.assertRaises(ValueError):
                label(LABELS, labels)

    def test_invalid_snapshot(self):
        for value in (None, A, [True], [], ["self-hosted"]):
            with self.assertRaises(ValueError):
                label({"data": {"labels": value}}, [A])

    def test_complete(self):
        self.assertEqual(check(pages(WEB, UNIT)), [101, 102])

    def test_partial_rerun(self):
        with self.assertRaisesRegex(ValueError, "missing a required"):
            check(pages(WEB))

    def test_wrong_identity(self):
        for changes in (dict(run_id=16), dict(run_attempt=1), dict(head_sha="b" * 40),
                        dict(run_attempt=2.0), dict(id=101), dict(id=True)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                check(pages(UNIT, dict(WEB, **changes)))

    def test_skipped_cancelled_or_pending(self):
        for result in ("failure", "skipped", "cancelled", "timed_out", None):
            with self.assertRaises(ValueError):
                check(pages(UNIT, dict(WEB, conclusion=result)))
        with self.assertRaises(ValueError):
            check(pages(UNIT, dict(WEB, status="in_progress")))

    def test_ambiguous_jobs(self):
        with self.assertRaises(ValueError):
            check(pages(UNIT, WEB, dict(WEB, id=103)))
        with self.assertRaises(ValueError):
            attempt(pages(UNIT), 17, 2, SHA, ["unit", "unit"])

    def test_incomplete_or_changed_pages(self):
        snapshot = pages(UNIT, WEB)
        with self.assertRaises(ValueError):
            check(snapshot[:1])
        snapshot[1]["total_count"] = 3
        with self.assertRaises(ValueError):
            check(snapshot)

    def test_other_jobs_do_not_count(self):
        extra = dict(WEB, name="optional", id=103, conclusion="skipped")
        self.assertEqual(check(pages(UNIT, WEB, extra)), [101, 102])
        with self.assertRaises(ValueError):
            check(pages(UNIT, extra))


if __name__ == "__main__":
    unittest.main()
