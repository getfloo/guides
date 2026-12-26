import io
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile, ZipInfo

from distributions import compare, records, summarize


class Distributions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.a = Path(temp.name) / "before"
        self.b = Path(temp.name) / "after"
        for directory in (self.a, self.b):
            directory.mkdir()
            (directory / "demo.whl").write_bytes(b"sample wheel bytes")

    def test_zip_timestamp_changes_only_outer_file(self):
        archives = []
        for day, directory in enumerate((self.a, self.b), 1):
            data = io.BytesIO()
            with ZipFile(data, "w") as archive:
                info = ZipInfo("demo.whl", (2026, 12, day, 0, 0, 0))
                archive.writestr(info, (directory / "demo.whl").read_bytes())
            archives.append(data.getvalue())
        self.assertEqual(len(archives[0]), len(archives[1]))
        self.assertNotEqual(*archives)
        self.assertEqual(compare(self.a, self.b), [])

    def test_same_size_changed_payload(self):
        (self.b / "demo.whl").write_bytes(b"sample wheel Bytes")
        self.assertEqual(compare(self.a, self.b), ["demo.whl"])

    def test_renamed_and_missing(self):
        (self.b / "demo.whl").rename(self.b / "new.whl")
        (self.a / "demo.tar.gz").write_bytes(b"source")
        self.assertEqual(compare(self.a, self.b), ["demo.tar.gz", "demo.whl", "new.whl"])

    def test_self_comparison_and_symlinks(self):
        with self.assertRaises(ValueError):
            compare(self.a, self.a)
        (self.b / "link.whl").symlink_to(self.a / "demo.whl")
        with self.assertRaises(ValueError):
            compare(self.a, self.b)

    def test_empty_and_unexpected(self):
        (self.a / "demo.whl").unlink()
        with self.assertRaises(ValueError):
            compare(self.a, self.b)
        (self.a / "demo.whl").touch()
        with self.assertRaises(ValueError):
            compare(self.a, self.b)
        (self.a / "demo.whl").write_bytes(b"wheel")
        (self.a / "log.txt").write_bytes(b"output")
        with self.assertRaises(ValueError):
            compare(self.a, self.b)

    def test_evidence(self):
        sample = summarize(records())
        self.assertEqual(sample["langchain-floo"], ([9940], 9))
        self.assertEqual(sample["langchain-floo-sandbox"], ([170466], 9))
        self.assertEqual(sample["ubuntu-latest"], (2, 31, 2, 3, None))
        for label, observed, cost in [
                ("floo-2vcpu-ubuntu-2404", (6, 116, 6, 2776), "0.0011278"),
                ("floo-2vcpu-4gib-ubuntu-2404", (10, 173, 7, 2059), "0.0007208")]:
            self.assertEqual(sample[label][:4], observed)
            self.assertEqual(f"{sample[label][4]:.7f}", cost)

    def test_incomplete_or_changed_comparison(self):
        rows = records()
        with self.assertRaises(ValueError):
            summarize(rows[:-1])
        for key, value in (("job", rows[1]["job"]), ("steps", "different"),
                           ("result", "failure"), ("subtree", "changed"), ("label", "other")):
            with self.assertRaises(ValueError):
                summarize([dict(rows[0], **{key: value})] + rows[1:])


if __name__ == "__main__":
    unittest.main()
