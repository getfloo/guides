"""Replay one retained failure. Both the support app and the receiver are local."""
import sqlite3
import unittest


def queue(app, actor, shop, delivery, now):
    # The authenticated actor comes from the session. The form supplies two IDs.
    with app:
        claimed = app.execute("""
            UPDATE deliveries SET state='queued'
            WHERE shop=? AND id=? AND state='failed'
              AND payload IS NOT NULL AND expires>?
              AND EXISTS (SELECT 1 FROM support WHERE actor=? AND shop=?)
        """, (shop, delivery, now, actor, shop))
        if not claimed.rowcount:
            return None
        return app.execute("""
            INSERT INTO attempts(shop, delivery, actor, event, target, status)
            SELECT shop, id, ?, event, target, 'pending' FROM deliveries
            WHERE shop=? AND id=?
        """, (actor, shop, delivery)).lastrowid


def dispatch(app, receiver, attempt, now, *, lose_reply=False):
    # Model a single worker. Check again at handoff, including on redelivery.
    row = app.execute("""
        SELECT a.shop, a.target, a.event, d.payload
        FROM attempts a JOIN deliveries d
          ON d.shop=a.shop AND d.id=a.delivery AND d.event=a.event AND d.target=a.target
        JOIN support s ON s.actor=a.actor AND s.shop=a.shop
        JOIN destinations t ON t.shop=a.shop AND t.target=a.target AND t.enabled=1
        WHERE a.id=? AND a.status='pending' AND d.state='queued'
          AND d.expires>? AND d.payload IS NOT NULL
    """, (attempt, now)).fetchone()
    if not row:
        return 'blocked'

    # Independent commit at a synthetic destination. Never fetch a URL.
    with receiver:
        receiver.execute('INSERT INTO applied VALUES (?,?,?,?) ON CONFLICT DO NOTHING', row)
        prior = receiver.execute(
            'SELECT payload FROM applied WHERE shop=? AND target=? AND event=?', row[:3]
        ).fetchone()
        if prior != (row[3],):
            return 'conflict'
    if lose_reply:
        return 'unknown'
    with app:
        app.execute("UPDATE attempts SET status='ack' WHERE id=?", (attempt,))
        app.execute("""
            UPDATE deliveries SET state='sent'
            WHERE (shop,id)=(SELECT shop,delivery FROM attempts WHERE id=?)
        """, (attempt,))
    return 'ack'


class Replay(unittest.TestCase):
    def setUp(self):
        self.app = sqlite3.connect(':memory:')
        self.receiver = sqlite3.connect(':memory:')
        self.addCleanup(self.app.close)
        self.addCleanup(self.receiver.close)
        self.app.executescript("""
            CREATE TABLE support(actor, shop, PRIMARY KEY(actor,shop));
            INSERT INTO support VALUES ('sam','A');
            CREATE TABLE destinations(shop, target, enabled, PRIMARY KEY(shop,target));
            INSERT INTO destinations VALUES ('A','orders',1),('B','orders',1);
            CREATE TABLE deliveries(shop,id,event,target,state,payload,expires,
                PRIMARY KEY(shop,id));
            INSERT INTO deliveries VALUES
                ('A',1,'evt-7','orders','failed','order-7',10),
                ('A',2,'evt-8','orders','failed','order-8',10),
                ('B',1,'evt-7','orders','failed','other-shop',10),
                ('A',3,'evt-9','orders','failed',NULL,10);
            CREATE TRIGGER immutable_event BEFORE UPDATE OF event,target,payload ON deliveries
            WHEN NEW.payload IS NOT NULL
            BEGIN SELECT RAISE(ABORT, 'cannot replace retained content'); END;
            CREATE TABLE attempts(id INTEGER PRIMARY KEY,shop,delivery,actor,event,target,status);
        """)
        self.receiver.execute(
            'CREATE TABLE applied(shop,target,event,payload,PRIMARY KEY(shop,target,event))'
        )

    def test_one_event_even_when_ack_is_lost(self):
        attempt = queue(self.app, 'sam', 'A', 1, 1)
        self.assertIsNone(queue(self.app, 'sam', 'A', 1, 2))
        self.assertEqual(dispatch(self.app, self.receiver, attempt, 3, lose_reply=True), 'unknown')
        self.assertEqual(dispatch(self.app, self.receiver, attempt, 4), 'ack')
        self.assertEqual(dispatch(self.app, self.receiver, attempt, 5), 'blocked')
        self.assertEqual(self.receiver.execute('SELECT * FROM applied').fetchall(),
                         [('A', 'orders', 'evt-7', 'order-7')])
        self.assertEqual(self.app.execute('SELECT actor,event,status FROM attempts').fetchall(),
                         [('sam','evt-7','ack')])
        self.assertEqual(self.app.execute(
            'SELECT shop,id,state FROM deliveries ORDER BY shop,id'
        ).fetchall(), [('A',1,'sent'), ('A',2,'failed'), ('A',3,'failed'), ('B',1,'failed')])

    def test_no_claim(self):
        for args in [('guest','A',1,1), ('sam','B',1,1), ('sam','A',3,1), ('sam','A',1,10)]:
            self.assertIsNone(queue(self.app, *args))
        self.assertEqual(self.app.execute('SELECT * FROM attempts').fetchall(), [])

    def test_check_expiry_again(self):
        attempt = queue(self.app, 'sam', 'A', 1, 9)
        self.assertEqual(dispatch(self.app, self.receiver, attempt, 10), 'blocked')
        self.assertEqual(self.receiver.execute('SELECT * FROM applied').fetchall(), [])

    def test_revoked_operator(self):
        attempt = queue(self.app, 'sam', 'A', 1, 1)
        self.app.execute('DELETE FROM support')
        self.assertEqual(dispatch(self.app, self.receiver, attempt, 2), 'blocked')
        self.assertEqual(self.receiver.execute('SELECT * FROM applied').fetchall(), [])

    def test_no_redirect(self):
        attempt = queue(self.app, 'sam', 'A', 1, 1)
        with self.assertRaises(sqlite3.IntegrityError):
            self.app.execute("UPDATE deliveries SET target='new' WHERE shop='A' AND id=1")
        self.app.execute('UPDATE destinations SET enabled=0')
        self.assertEqual(dispatch(self.app, self.receiver, attempt, 2), 'blocked')
        self.assertEqual(self.receiver.execute('SELECT * FROM applied').fetchall(), [])

    def test_conflicting_receipt_needs_review(self):
        self.receiver.execute("INSERT INTO applied VALUES ('A','orders','evt-7','different')")
        attempt = queue(self.app, 'sam', 'A', 1, 1)
        self.assertEqual(dispatch(self.app, self.receiver, attempt, 2), 'conflict')
        self.assertEqual(self.app.execute('SELECT status FROM attempts').fetchone(), ('pending',))
        self.assertEqual(self.receiver.execute('SELECT payload FROM applied').fetchall(), [('different',)])


if __name__ == '__main__':
    unittest.main(verbosity=2)
