"""Exercise a migration and replica startup in either order on disposable Postgres."""
from concurrent.futures import ThreadPoolExecutor
from subprocess import CalledProcessError
import unittest

from shared import database


def migrate(sql):
    # Commit the expansion and its receipt together. A later step can still fail.
    sql("""
        BEGIN;
        SELECT pg_advisory_xact_lock(407);
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT FROM migrations WHERE version = 1) THEN
            ALTER TABLE items ADD COLUMN aisle text;
            INSERT INTO migrations VALUES (1);
          END IF;
        END $$;
        COMMIT;
    """)
    # A separate transaction. If an old row is invalid, neither change sticks.
    sql("""
        BEGIN;
        SELECT pg_advisory_xact_lock(407);
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT FROM migrations WHERE version = 2) THEN
            ALTER TABLE items ADD CONSTRAINT nonnegative CHECK (qty >= 0);
            INSERT INTO migrations VALUES (2);
          END IF;
        END $$;
        COMMIT;
    """)


def startup(sql):
    # Explicit fields common to both schemas. Starting a replica never runs DDL.
    return sql("SELECT qty FROM items WHERE id = 1")


class Cutover(unittest.TestCase):
    def setUp(self):
        self.sql = self.enterContext(database())
        self.sql("""
            CREATE TABLE migrations (version int PRIMARY KEY);
            CREATE TABLE items (id int PRIMARY KEY, qty int NOT NULL);
            INSERT INTO items VALUES (1, 7), (2, -1);
        """)

    def replicas(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            return list(pool.map(startup, [self.sql] * 6))

    def test_start_before_migration(self):
        with self.assertRaises(CalledProcessError) as error:
            self.sql("SELECT aisle FROM items WHERE id = 1")
        self.assertIn("42703", error.exception.stderr)  # undefined column
        self.assertEqual(self.replicas(), ["7"] * 6)
        self.assertEqual(self.sql("SELECT count(*) FROM migrations"), "0")

    def test_failed_command_then_retry(self):
        with self.assertRaises(CalledProcessError) as error:
            migrate(self.sql)
        self.assertIn("23514", error.exception.stderr)  # check violation
        self.assertEqual(self.sql("SELECT version FROM migrations"), "1")
        self.assertEqual(self.sql("SELECT count(aisle) FROM items"), "0")

        # The previous revision continues using its original columns.
        self.sql("UPDATE items SET qty = qty - 1 WHERE id = 1")
        self.assertEqual(startup(self.sql), "6")
        # Simulated stock count confirmed item 2 has no remaining units.
        self.sql("UPDATE items SET qty = 0 WHERE id = 2")
        migrate(self.sql)
        migrate(self.sql)  # completion receipt lost after commit
        self.assertEqual(self.replicas(), ["6"] * 6)
        self.assertEqual(self.sql("SELECT version FROM migrations ORDER BY 1"), "1\n2")
        with self.assertRaises(CalledProcessError) as invalid:
            self.sql("UPDATE items SET qty = -1 WHERE id = 1")
        self.assertIn("23514", invalid.exception.stderr)
        self.assertEqual(startup(self.sql), "6")


if __name__ == "__main__":
    unittest.main(verbosity=2)
