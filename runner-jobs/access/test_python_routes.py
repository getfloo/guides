import unittest
from decimal import Decimal

from python_routes import BUILD, FLOO, GITHUB, check_labels, records, replay


class PythonRoutes(unittest.TestCase):
    def test_sample(self):
        self.assertEqual(replay(records()), (60, Decimal("0.0025"), 35))

    def test_skip_never_counts_even_with_a_label(self):
        rows = records()
        publish = rows[0]["jobs"]["publish"]
        self.assertEqual(publish["labels"], [FLOO])
        publish["completed_at"] = None
        self.assertEqual(replay(rows)[0], 60)

    def test_pr_cannot_be_evidence_for_publishing(self):
        rows = records()
        rows[1]["jobs"]["publish"]["conclusion"] = "success"
        with self.assertRaises(ValueError):
            replay(rows)

    def test_require_upload_download_and_publication(self):
        for i, job in ((0, "build"), (-1, "publish")):
            rows = records()
            rows[i]["jobs"][job]["completed_actions"].pop()
            with self.assertRaises(ValueError):
                replay(rows)

    def test_missing_repeated_or_unmatched(self):
        rows = records()
        for sample in (rows[:-1], rows + rows[:1], [dict(rows[0], head=rows[2]["head"])] + rows[1:]):
            with self.assertRaises(ValueError):
                replay(sample)

    def test_split(self):
        check_labels({"jobs": {"build": {"runs-on": BUILD}, "publish": {"runs-on": GITHUB}}})

    def test_shared_switch_or_both_on_floo(self):
        for build, publish in ((BUILD, BUILD), (FLOO, GITHUB), (BUILD, FLOO)):
            with self.assertRaises(ValueError):
                check_labels({"jobs": {"build": {"runs-on": build}, "publish": {"runs-on": publish}}})


if __name__ == "__main__":
    unittest.main()
