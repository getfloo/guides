"""Exercise signed-out preflight on a temporary copy, with no deploy or account."""
from decimal import Decimal
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SALE = Path(__file__).with_name("floo.app.toml").read_text()
BASELINE = SALE.replace("min_instances = 10", "min_instances = 1")


def preflight(raw, target):
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "app"
        repo.mkdir()
        (repo / "floo.app.toml").write_text(raw)
        (repo / "Dockerfile").write_text("FROM scratch\nEXPOSE 3000\n")
        env = dict(PATH=os.environ["PATH"], HOME=tmp, GIT_CONFIG_NOSYSTEM="1",
                   FLOO_CONFIG_DIR=str(Path(tmp) / ".floo"), FLOO_NO_UPDATE_CHECK="1",
                   FLOO_API_URL="http://127.0.0.1:1")

        def run(*args):
            return subprocess.check_output(args, cwd=repo, env=env, timeout=30, text=True)

        run("git", "init", "-q")
        run("git", "add", "Dockerfile", "floo.app.toml")
        run("git", "-c", "user.name=Sample", "-c", "user.email=test@example.invalid",
            "commit", "-qm", "Parsing fixture")
        data = json.loads(run("floo", "deploy", "--preflight", "--env", target, "--json"))["data"]
        if not data["valid"] or data["deploy_plan"]["code"] != "NOT_AUTHENTICATED":
            raise ValueError("expected a valid signed-out manifest")
        row, = data["runtime_plan"]
        if (row["service"], row["env"]) != ("web", target):
            raise ValueError("wrong service or environment")
        return row["locally_resolved"]



def check_bounds(raw, target, expected):
    plan = preflight(raw, target)
    bounds = plan["min_instances"], plan["max_instances"]
    if bounds != expected:
        raise ValueError(f"{target}: expected {expected}, got {bounds}")


def extra_idle_credits(minutes):
    # Nine additional 1-vCPU, 512-MiB instances, all idle. Illustrative rates.
    return 9 * Decimal(minutes) / 60 * (Decimal("0.01503") + Decimal("0.5") * Decimal("0.01503"))


class TicketSale(unittest.TestCase):
    def test_sale(self):
        check_bounds(SALE, "prod", (10, 10))
        for other in ("dev", "preview"):
            check_bounds(SALE, other, (0, 3))

    def test_missing_ceiling(self):
        bad = SALE.replace("max_instances = 10", "")
        with self.assertRaisesRegex(ValueError, r"got \(10, 3\)"):
            check_bounds(bad, "prod", (10, 10))

    def test_baseline_keeps_room_for_demand(self):
        check_bounds(BASELINE, "prod", (1, 10))
        with self.assertRaisesRegex(ValueError, r"got \(10, 10\)"):
            check_bounds(SALE, "prod", (1, 10))

    def test_cost_includes_time_outside_sale(self):
        self.assertEqual(extra_idle_credits(15), Decimal("0.05072625"))
        self.assertEqual(extra_idle_credits(25), Decimal("0.08454375"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
