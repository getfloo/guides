"""Synthetic, local history pages. No network, credentials or customer log data."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import UUID

START = "2026-01-01T00:00:00Z"
END = "2026-01-01T00:01:00Z"
STAMP = "2026-01-01T00:00:20Z"


def event(status=200, at=STAMP):
    return dict(timestamp=at, method="GET", path="/lookup", host="example.invalid",
                status_code=status, latency_ms=7, access_mode="accounts", user_identity=None,
                app_consumer_api_key_id=None, rejection_reason=None)


class Expired(Exception):
    pass


class History:
    """Opaque cursor is a page boundary. Internal IDs never appear in event fields."""
    def __init__(self):
        self.rows = {1: event(500, START), 2: event(), 3: event(),
                     4: event(401), 5: event(200, END)}

    def page(self, since, until, cursor):
        ids = [k for k, row in self.rows.items() if since <= row["timestamp"] < until]
        ids.sort(key=lambda k: (self.rows[k]["timestamp"], k), reverse=True)
        if cursor:
            anchor = UUID(cursor).int
            if anchor not in ids:
                raise Expired()
            ids = ids[ids.index(anchor) + 1:]
        return {"app_name": "fixture", "requests": [self.rows[k] for k in ids[:2]],
                "total": len(ids[:2]),
                "next_cursor": str(UUID(int=ids[1])) if len(ids) > 2 else None}


def encode(data):
    return json.dumps(data, sort_keys=True).encode()


def capture(page, root):
    # Small, fixed interval. Publish only after the complete walk.
    rows = []
    cursor = None
    while True:
        response = page(START, END, cursor)
        rows.extend(response["requests"])
        cursor = response["next_cursor"]
        if not cursor:
            break
    body = encode({"app": "fixture", "since": START, "until": END, "rows": rows})
    key = sha256(body).hexdigest()
    path = root / (key + ".json")
    temp = root / (key + ".part")
    temp.write_bytes(body)
    temp.replace(path)
    return key


def read(root, key):
    body = (root / (key + ".json")).read_bytes()
    if sha256(body).hexdigest() != key:
        raise ValueError("archive changed")
    return json.loads(body)["rows"]


def missing(expected, archived):
    # Compare multiplicities of payloads. This cannot identify a specific attempt.
    return Counter(map(encode, expected)) - Counter(map(encode, archived))


class Archive(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = History()

    def test_retry_after_lost_receipt_preserves_identical_attempts(self):
        capture(self.source.page, self.root)
        key = capture(self.source.page, self.root)
        self.assertEqual(len(list(self.root.glob("*.json"))), 1)
        self.source.rows.clear()
        self.assertEqual(read(self.root, key), [event(401), event(), event(), event(500, START)])

    def test_late_row_before_cursor_needs_second_pass(self):
        def delayed(*args):
            result = self.source.page(*args)
            if args[-1] is None:
                self.source.rows[6] = event(503)
            return result

        first = capture(delayed, self.root)
        second = capture(self.source.page, self.root)
        self.assertNotEqual(first, second)
        self.assertEqual(missing(read(self.root, second), read(self.root, first)),
                         Counter([encode(event(503))]))
        self.assertEqual(len(read(self.root, second)), 5)

    def test_expired_cursor_never_publishes_partial_file(self):
        def expire(*args):
            page = self.source.page(*args)
            self.source.rows.pop(UUID(page["next_cursor"]).int)
            return page

        with self.assertRaises(Expired):
            capture(expire, self.root)
        self.assertEqual(list(self.root.iterdir()), [])
        key = capture(self.source.page, self.root)
        self.assertEqual(missing([event(), event()], read(self.root, key)), Counter([encode(event())]))

    def test_two_matching_exports_can_both_miss_a_denial(self):
        del self.source.rows[4]
        one = capture(self.source.page, self.root)
        two = capture(self.source.page, self.root)
        self.assertEqual(one, two)
        self.assertEqual(missing([event(401)], read(self.root, two)), Counter([encode(event(401))]))

    def test_changed_file_fails_readback(self):
        key = capture(self.source.page, self.root)
        (self.root / (key + ".json")).write_bytes(b'{"rows":[]}')
        with self.assertRaisesRegex(ValueError, "archive changed"):
            read(self.root, key)


if __name__ == "__main__":
    unittest.main(verbosity=2)
