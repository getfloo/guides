"""Apply one membership check to a list, detail view and fresh CSV export."""
import csv
from io import StringIO
import sqlite3
from unittest import TestCase, main


def records(db, user, org, number=None):
    # user comes from the verified session. The selected org and number are untrusted.
    return db.execute("""
        SELECT r.number, r.label FROM report r
        JOIN membership m ON m.org = r.org
        WHERE m.user = :user AND r.org = :org
          AND (:number IS NULL OR r.number = :number)
        ORDER BY r.number
    """, {"user": user, "org": org, "number": number}).fetchall()


def export(db, user, org):
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(("number", "label"))
    writer.writerows(records(db, user, org))
    return output.getvalue()


class Reports(TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE membership(user TEXT NOT NULL, org TEXT NOT NULL, PRIMARY KEY(user, org));
            CREATE TABLE report(org TEXT NOT NULL, number INTEGER NOT NULL,
                                label TEXT NOT NULL, PRIMARY KEY(org, number));
            INSERT INTO membership VALUES ('sam','A'),('lee','B'),('kim','A'),('kim','B');
            INSERT INTO report VALUES ('A',7,'A orders'),('A',8,'A stock'),('B',7,'B orders');
        """)

    def check_views(self, user, org, expected):
        self.assertEqual(records(self.db, user, org), expected)
        self.assertEqual(records(self.db, user, org, 7), [r for r in expected if r[0] == 7])
        rows = list(csv.reader(StringIO(export(self.db, user, org))))
        self.assertEqual(rows, [["number", "label"]] + [[str(n), label] for n, label in expected])

    def test_same_number_in_two_orgs(self):
        self.check_views("sam", "A", [(7, "A orders"), (8, "A stock")])
        self.check_views("lee", "B", [(7, "B orders")])

    def test_selected_org_does_not_grant_access(self):
        for user, org in [("sam", "B"), ("lee", "A"), ("unknown", "A")]:
            with self.subTest(user=user, org=org):
                self.check_views(user, org, [])

    def test_membership_changes_before_next_export(self):
        self.check_views("kim", "A", [(7, "A orders"), (8, "A stock")])
        with self.db:
            self.db.execute("DELETE FROM membership WHERE user='kim' AND org='A'")
        self.check_views("kim", "A", [])
        self.check_views("kim", "B", [(7, "B orders")])


if __name__ == "__main__":
    main(verbosity=2)
