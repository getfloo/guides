"""Compare reattaching a Docker volume with restoring an immutable index."""
import hashlib
from pathlib import Path
import subprocess
import unittest


IMAGE = "python:3.12-alpine@sha256:f78d4aeebc7903c6a445e7480e2d765dc0f67e6d235564e66f1f556172e60612"
PROGRAM = Path(__file__).with_name("index.py").read_text()


def container(*args, volume=None, data=b""):
    cmd = ["docker", "run", "--rm", "-i", "--network", "none"]
    if volume:
        cmd.extend(["--mount", f"type=volume,source={volume},target=/index"])
    return subprocess.check_output([*cmd, IMAGE, "python", "-c", PROGRAM, *args],
                                   input=data, timeout=180)


class Replacement(unittest.TestCase):
    def setUp(self):
        # Docker assigns a fresh name. Remove only that volume, even after a test failure.
        self.volume = subprocess.check_output(["docker", "volume", "create"], text=True).strip()
        self.addCleanup(subprocess.check_output, ["docker", "volume", "rm", self.volume])
        self.snapshot = container("create", volume=self.volume)
        self.expected = hashlib.sha256(self.snapshot).hexdigest()

    def test_replacement(self):
        self.assertEqual(container("lookup"), b"unavailable\n")
        self.assertEqual(container("lookup", volume=self.volume), b"SKU-42\n")
        self.assertEqual(container("reload", self.expected, data=self.snapshot), b"SKU-42\n")

    def test_reject_partial_or_damaged_download(self):
        for bad in (self.snapshot[:-1], b"!" + self.snapshot[1:]):
            with self.subTest(size=len(bad)):
                self.assertEqual(container("reload", self.expected, data=bad), b"rejected\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
