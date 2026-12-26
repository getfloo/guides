from io import BytesIO
import unittest

import retry


class EarlierBuild(unittest.TestCase):
    def setUp(self):
        self.data = retry.snapshot()
        self.consumer = self.data["jobs"][-1]

    def test_recorded_merge_and_head_are_different(self):
        self.assertNotEqual(self.consumer["head_sha"], self.consumer["checkout"])
        self.assertEqual(retry.check(self.data), 22)

    def test_head_checkout_would_change_the_input(self):
        self.consumer["checkout"] = self.consumer["head_sha"]
        self.assertRaises(ValueError, retry.check, self.data)

    def test_same_name_replacement(self):
        self.consumer["artifact_id"] += 1
        self.assertRaises(ValueError, retry.check, self.data)

    def test_digest_drift(self):
        self.consumer["digest"] = "sha256:" + "0" * 64
        self.assertRaises(ValueError, retry.check, self.data)

    def test_other_run(self):
        self.data["artifact"]["workflow_run"]["id"] += 1
        self.assertRaises(ValueError, retry.check, self.data)

    def test_expired_during_download(self):
        self.data["artifact"]["expires_at"] = self.consumer["step"]["completed_at"]
        self.assertRaises(ValueError, retry.check, self.data)

    def test_missing_download(self):
        self.consumer["step"]["conclusion"] = "skipped"
        self.assertRaises(ValueError, retry.check, self.data)

    def test_wrong_package_in_same_archive(self):
        self.consumer["source"] = "other.tar.gz"
        self.assertRaises(ValueError, retry.check, self.data)

    def test_carried_download(self):
        self.consumer["step"] = self.data["jobs"][1]["step"]
        self.assertRaises(ValueError, retry.check, self.data)

    def test_truncated_extra_and_wrong_bytes(self):
        for length in (12, retry.SIZE, retry.SIZE + 1):
            with self.subTest(length=length):
                self.assertRaises(ValueError, retry.check_zip, BytesIO(b"x" * length))


if __name__ == "__main__":
    unittest.main()
