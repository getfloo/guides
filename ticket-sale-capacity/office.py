"""Compare local weekday intent to static, signed-out Floo preflight results."""
from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo
import unittest

from check import preflight


LONDON = ZoneInfo("Europe/London")
MANIFEST = """[app]
name = "staff-planner"

[services.web]
type = "web"
path = "."
port = 3000

[environments.prod.resources]
min_instances = {minimum}
max_instances = 3
"""


def desired_minimum(now):
    """Example policy only. Allow ten minutes for preparation before opening."""
    if now.utcoffset() is None:
        raise ValueError("expected an instant with a timezone")
    local = now.astimezone(LONDON)
    return int(local.weekday() < 5 and time(7, 50) <= local.time() < time(18))


def action(now, applied):
    # Re-evaluate on receipt. A late Friday command must not override Monday.
    wanted = desired_minimum(now)
    if applied == wanted:
        return "unchanged"
    return "reserve" if wanted else "allow scale-down"


def utc(day, hour, minute=0):
    return datetime.fromisoformat(day).replace(hour=hour, minute=minute, tzinfo=UTC)


class Office(unittest.TestCase):
    def test_first_weekday_after_each_clock_change(self):
        for day, start_hour in [("2026-03-27", 7), ("2026-03-30", 6),
                                ("2026-10-23", 6), ("2026-10-26", 7)]:
            with self.subTest(day=day):
                self.assertEqual(desired_minimum(utc(day, start_hour, 49)), 0)
                self.assertEqual(desired_minimum(utc(day, start_hour, 50)), 1)
                self.assertEqual(desired_minimum(utc(day, start_hour + 10, 59)), 1)
                self.assertEqual(desired_minimum(utc(day, start_hour + 11)), 0)

    def test_fixed_utc_is_late_in_summer(self):
        summer = utc("2026-07-06", 7, 50)
        self.assertEqual(summer.astimezone(LONDON).time(), time(8, 50))
        self.assertEqual(action(utc("2026-07-06", 6, 50), 0), "reserve")

    def test_weekend_and_delayed_action(self):
        self.assertEqual(action(utc("2026-03-28", 10), 1), "allow scale-down")
        self.assertEqual(action(utc("2026-03-29", 10), 0), "unchanged")
        self.assertEqual(action(utc("2026-03-30", 8), 1), "unchanged")
        with self.assertRaises(ValueError):
            desired_minimum(datetime(2026, 3, 30, 8))

    def test_static_plans_do_not_follow_the_clock(self):
        monday = utc("2026-03-30", 7)
        saturday = utc("2026-04-04", 7)
        for minimum in (0, 1):
            raw = MANIFEST.format(minimum=minimum)
            plan = preflight(raw, "prod")
            floor = plan["min_instances"]
            self.assertEqual((floor, plan["max_instances"]), (minimum, 3))
            self.assertEqual(preflight(raw, "dev")["min_instances"], 0)
            self.assertEqual(action(monday, floor), "unchanged" if minimum else "reserve")
            self.assertEqual(action(saturday, floor), "allow scale-down" if minimum else "unchanged")


if __name__ == "__main__":
    unittest.main(verbosity=2)
