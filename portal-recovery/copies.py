"""Replay a synthetic, closed inventory. No discovery or provider calls."""
from dataclasses import dataclass, replace
import unittest

APPROVED = {"francecentral", "francesouth"}  # example contract, not a list of all EU regions


@dataclass(frozen=True)
class Copy:
    region: str
    evidence: str
    destinations: tuple[str, ...] = ()


# Keep the required routes independent of the evidence being checked.
ROUTES = {
    "app": {"app-backup", "runtime"},
    "database": {"base", "wal"},
    "files": {"prior-versions", "secondary"},
    "gateway": {"log-store"},
    "runtime": {"log-store"},
    "admin-activity": {"log-store"},
    "log-store": {"export"},
    "restore": {"restored-app", "restored-db", "restored-files"},
}
REQUIRED = set(ROUTES).union(*ROUTES.values())
SAMPLE = {name: Copy("francecentral", f"sample/{name}", tuple(sorted(ROUTES.get(name, ()))))
          for name in REQUIRED}
SAMPLE["secondary"] = replace(SAMPLE["secondary"], region="francesouth")


def holds(records):
    """Check every listed destination, including extra copies and onward exports."""
    required = REQUIRED.union(*(item.destinations for item in records.values()))
    problems = {f"missing {key}" for key in required - records.keys()}
    for key, item in records.items():
        if not item.evidence.strip():
            problems.add(f"unverified {key}")
        if item.region not in APPROVED:
            problems.add(f"region {key}")
        for dest in ROUTES.get(key, set()).difference(item.destinations):
            problems.add(f"route {key} to {dest}")
    return problems


class Inventory(unittest.TestCase):
    def test_declared_paths(self):
        self.assertEqual(holds(SAMPLE), set())

    def test_missing_copy(self):
        for name in REQUIRED:
            with self.subTest(name=name):
                rows = SAMPLE.copy()
                del rows[name]
                self.assertIn(f"missing {name}", holds(rows))

    def test_unknown_location_and_missing_evidence(self):
        rows = SAMPLE | {"files": replace(SAMPLE["files"], region="auto"),
                         "wal": replace(SAMPLE["wal"], evidence=" ")}
        self.assertEqual(holds(rows), {"region files", "unverified wal"})

    def test_outside_secondary_or_restore(self):
        for name in ("secondary", "restored-app", "restored-db", "restored-files"):
            rows = SAMPLE | {name: replace(SAMPLE[name], region="eastus")}
            self.assertEqual(holds(rows), {f"region {name}"})

    def test_activity_route_removed_while_store_still_exists(self):
        rows = SAMPLE | {"admin-activity": replace(SAMPLE["admin-activity"], destinations=())}
        self.assertEqual(holds(rows), {"route admin-activity to log-store"})

    def test_new_onward_export(self):
        rows = SAMPLE | {"export": replace(SAMPLE["export"], destinations=("analytics",))}
        self.assertEqual(holds(rows), {"missing analytics"})
        rows["analytics"] = Copy("eastus", "sample/analytics")
        self.assertEqual(holds(rows), {"region analytics"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
