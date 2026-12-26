"""Exercise app-owned OAuth state across three revisions of one review app."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import secrets
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest


URL = "https://catalog-preview-login.example.test/auth/callback"
BROWSER = "test-browser-session"
# A new preview may reuse a hostname. Scope storage to the preview lifetime.
PREVIEW = "review-17"
PROVIDER = "test-provider"


class Revision:
    def __init__(self, store, build, *, lifetime=PREVIEW, callback=URL):
        self.path, self.build = store, build
        self.lifetime, self.callback = lifetime, callback

    def begin(self, browser, now):
        if self.callback != URL:
            raise ValueError("unregistered callback")
        state = secrets.token_urlsafe(32)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO pending VALUES (?,?,?,?,?,?)",
                       (state, browser, self.lifetime, PROVIDER, self.callback, now + 300))
        return self.callback, state

    def finish(self, state, browser, now, *, provider=PROVIDER):
        # Each handler opens an independent connection. Do not consume another
        # browser's state or accept two concurrent deliveries.
        with closing(sqlite3.connect(self.path)) as db, db:
            used = db.execute(
                """DELETE FROM pending WHERE state=? AND browser=? AND lifetime=?
                   AND provider=? AND callback=? AND expires>?""",
                (state, browser, self.lifetime, provider, self.callback, now),
            )
            return self.build if used.rowcount == 1 else None


class Preview(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Path(temp.name) / "preview.db"
        with closing(sqlite3.connect(self.store)) as db:
            db.execute("""CREATE TABLE pending(state TEXT PRIMARY KEY, browser TEXT,
                          lifetime TEXT, provider TEXT, callback TEXT, expires INTEGER)""")
        self.one, self.two, self.three = [Revision(self.store, n) for n in (1, 2, 3)]

    def test_same_url_across_updates(self):
        first, a = self.one.begin(BROWSER, 0)
        second, b = self.two.begin(BROWSER, 10)
        self.assertEqual(self.two.finish(a, BROWSER, 11), 2)
        third, c = self.three.begin(BROWSER, 20)
        self.assertEqual([first, second, third], [URL] * 3)
        self.assertEqual(self.three.finish(b, BROWSER, 21), 3)
        self.assertIsNone(self.three.finish(a, BROWSER, 22))
        self.assertEqual(self.three.finish(c, BROWSER, 24), 3)

    def test_wrong_destination_browser_provider_or_lifetime(self):
        _, state = self.one.begin(BROWSER, 0)
        for wrong in (URL + "/", URL.replace("login.", "other."), URL.replace("https:", "http:")):
            other = Revision(self.store, 2, callback=wrong)
            with self.assertRaises(ValueError):
                other.begin(BROWSER, 1)
            self.assertIsNone(other.finish(state, BROWSER, 2))
        fresh = Revision(self.store, 3, lifetime="review-18")
        self.assertIsNone(fresh.finish(state, BROWSER, 3))
        self.assertIsNone(self.two.finish(state, "another-browser", 4))
        self.assertIsNone(self.two.finish(state, BROWSER, 5, provider="different"))
        self.assertIsNone(self.two.finish("missing", BROWSER, 6))
        self.assertEqual(self.three.finish(state, BROWSER, 7), 3)
        _, stale = self.three.begin(BROWSER, 8)
        self.assertIsNone(self.three.finish(stale, BROWSER, 308))

    def test_only_one_callback_can_consume_state(self):
        _, state = self.one.begin(BROWSER, 0)
        barrier = Barrier(2)

        def deliver(revision):
            barrier.wait(timeout=5)
            return revision.finish(state, BROWSER, 5)

        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(deliver, (self.two, self.three)))
        self.assertEqual(results.count(None), 1)
        self.assertIn(next(x for x in results if x is not None), (2, 3))


if __name__ == "__main__":
    unittest.main(verbosity=2)
