"""Test an authenticated synthetic download against evidence outside the restore."""
import hashlib
import sqlite3
import unittest

NEW = b"project north, invoice 7, revision 2"
OLD = b"project north, invoice 7, revision 1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


# Independent receipt captured when the original upload was acknowledged.
RECEIPT = ("north", 7, 2, digest(NEW))


def download(db, files, grants, viewer, receipt):
    """Viewer and grants come from trusted, current identity and policy sources."""
    project, invoice, revision, expected = receipt
    if grants is None:
        return 503, b""
    if (viewer, project) not in grants:
        return 403, b""
    row = db.execute("SELECT revision, object_key, digest FROM invoices "
                     "WHERE project=? AND id=?", (project, invoice)).fetchone()
    if row is None or row[0] != revision or row[2] != expected:
        return 503, b""
    data = files.get(row[1])
    if data is None or digest(data) != expected:
        return 503, b""
    return 200, data


class Recovery(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE invoices(project TEXT, id INTEGER, revision INTEGER,
                                  object_key TEXT, digest TEXT, PRIMARY KEY(project,id));
            CREATE TABLE restored_grants(viewer TEXT, project TEXT);
            INSERT INTO restored_grants VALUES('former','north');
        """)
        self.db.executemany("INSERT INTO invoices VALUES (?,?,?,?,?)",
                            [("north", 7, 2, "n2", digest(NEW)),
                             ("south", 7, 2, "s2", digest(b"other project"))])
        self.files = {"n2": NEW, "s2": b"other project"}
        self.grants = {("client", "north"), ("neighbor", "south")}

    def read(self, viewer="client"):
        return download(self.db, self.files, self.grants, viewer, RECEIPT)

    def test_consistent_but_stale_restore(self):
        self.db.execute("UPDATE invoices SET revision=1, object_key='n1', digest=? "
                        "WHERE project='north'", (digest(OLD),))
        self.files = {"n1": OLD}
        self.assertEqual(self.read(), (503, b""))

    def test_reuploaded_identical_bytes_still_need_current_revision(self):
        self.db.execute("UPDATE invoices SET revision=1 WHERE project='north'")
        self.assertEqual(self.read(), (503, b""))

    def test_missing_truncated_or_misdirected_file(self):
        for files in ({}, {"n2": NEW[:-1]}, {"n2": self.files["s2"]}):
            with self.subTest(files=files):
                self.files = files
                self.assertEqual(self.read(), (503, b""))

    def test_missing_record(self):
        self.db.execute("DELETE FROM invoices WHERE project='north'")
        self.assertEqual(self.read(), (503, b""))

    def test_current_grants_required(self):
        self.grants = None
        self.assertEqual(self.read(), (503, b""))

    def test_first_useful_read(self):
        self.assertIn(("former", "north"), self.db.execute("SELECT * FROM restored_grants"))
        self.assertEqual(self.read("former"), (403, b""))
        self.assertEqual(self.read("neighbor"), (403, b""))
        self.assertEqual(self.read(), (200, NEW))


if __name__ == "__main__":
    unittest.main(verbosity=2)
