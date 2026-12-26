import unittest
from unittest.mock import patch

from mounts import local_builder, verify


class TestReceipts(unittest.TestCase):
    def setUp(self):
        self.results = [("one", 0, b"A"), ("one", 0, b"A"), ("two", 1, b"AB"),
                        ("three", 0, b"AB"), ("four", 1, b"CB")]

    def test_expected_receipts(self):
        verify(*self.results)

    def reject(self, index, receipt):
        self.results[index] = receipt
        with self.assertRaises(ValueError):
            verify(*self.results)

    def test_rerun_instead_of_layer_hit(self):
        self.reject(1, ("new", 1, b"A"))

    def test_same_layer_cannot_prove_mount_hit(self):
        self.reject(2, ("one", 1, b"AB"))

    def test_empty_warm_cache(self):
        self.reject(2, ("two", 0, b"AB"))

    def test_primed_fresh_cache(self):
        self.reject(3, ("three", 1, b"AB"))

    def test_same_counts_different_output(self):
        self.reject(3, ("three", 0, b"A"))

    def test_stale_input_ignored(self):
        self.reject(4, ("four", 2, b"AB"))

    @patch.dict("os.environ", {"DOCKER_HOST": ""})
    @patch("mounts.docker", side_effect=["remote", "tcp://example.invalid"])
    def test_reject_remote_context(self, docker):
        with self.assertRaises(SystemExit):
            local_builder()
        self.assertEqual(docker.call_count, 2)


if __name__ == "__main__":
    unittest.main()
