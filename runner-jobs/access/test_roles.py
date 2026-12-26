import unittest

from roles import describe, records, replay


class JobRoles(unittest.TestCase):
    def setUp(self):
        self.rows = records()
        self.jobs = {r["job"]["name"]: r for r in self.rows}

    def test_same_label_distinct_access(self):
        roles = {r["role"]: r for r in replay(self.rows)}
        summary, cut, release = [roles[k] for k in ("pr-check", "cut", "release")]
        self.assertEqual(len({r["label"] for r in (summary, cut, release)}), 1)
        self.assertEqual(summary["requested"], {"contents": "read"})
        self.assertEqual(cut["requested"], {"actions": "write", "contents": "write"})
        self.assertEqual(release["requested"],
                         {"contents": "write", "id-token": "write", "attestations": "write"})
        self.assertEqual(release["environment"], "release")
        self.assertEqual(release["persist"], "none")
        self.assertFalse(release["post"])

    def test_post_step_with_either_setting(self):
        test, cut = [describe(self.jobs[k]) for k in ("test", "cut")]
        self.assertTrue(test["post"] and cut["post"])
        self.assertEqual(test["persist"], "default true")
        self.assertEqual(cut["persist"], "false")
        self.assertEqual(cut["requested"]["actions"], "write")

    def test_job_permissions_replace_workflow(self):
        row = self.jobs["pr-check"]
        row["workflow"]["jobs"]["pr-check"]["permissions"] = {}
        self.assertEqual(describe(row)["requested"], {})

    def test_missing_role(self):
        for rows in (self.rows[:-1], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                replay(rows)

    def test_mismatched_job(self):
        for key, value in (("id", 1), ("run_id", 1), ("head_sha", "a"*40), ("run_attempt", 2),
                           ("labels", ["other"]), ("conclusion", "cancelled"), ("steps", [])):
            row = self.jobs["test"]
            with self.subTest(key=key), self.assertRaises(ValueError):
                describe(dict(row, job=dict(row["job"], **{key: value})))

    def test_unknown_checkout(self):
        row = self.jobs["test"]
        row["workflow"]["jobs"]["test"]["steps"][0]["uses"] = "actions/checkout@main"
        with self.assertRaisesRegex(ValueError, "pinned"):
            describe(row)


if __name__ == "__main__":
    unittest.main()
