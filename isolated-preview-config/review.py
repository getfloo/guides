"""Check one team's policy separately from a signed-out manifest preflight."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest


SAMPLE = Path(__file__).with_name("review.toml").read_text()
PUBLIC_ROUTE = """
[[routes]]
path = "/"
access = "public"
service = "web"
"""
REVIEWERS = {"reviewer-a", "reviewer-b"}


def decision(raw, active, invited):
    """This app intentionally uses default routing and one shared reviewer list."""
    config = tomllib.loads(raw)
    env = config.get("environments", {})
    if env.get("prod", {}).get("access_mode", config["app"].get("access_mode")) != "public":
        return "prod is not explicitly public"
    if env.get("preview", {}).get("access_mode") != "accounts":
        return "missing preview restriction"
    if "routes" in config:
        return "review the explicit table separately"
    if active is None or invited is None:
        return "unknown membership"
    if (active | invited) - REVIEWERS:
        return "unexpected member or invitation"
    if not active:
        return "no active reviewer"
    return "ready for live checks"


def preflight(raw, target):
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "app"
        repo.mkdir()
        (repo / "floo.app.toml").write_text(raw)
        (repo / "Dockerfile").write_text("FROM scratch\nEXPOSE 8080\n")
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
        return [(r["service"], r["env"]) for r in data["runtime_plan"]]


class Review(unittest.TestCase):
    def test_both_targets(self):
        for target in ("preview", "prod"):
            self.assertEqual(preflight(SAMPLE, target), [("web", target)])
        self.assertEqual(decision(SAMPLE, REVIEWERS, set()), "ready for live checks")

    def test_valid_route_still_requires_review(self):
        raw = SAMPLE + PUBLIC_ROUTE
        self.assertEqual(preflight(raw, "preview"), [("web", "preview")])
        self.assertEqual(decision(raw, REVIEWERS, set()), "review the explicit table separately")

    def test_wrong_environment(self):
        renamed = SAMPLE.replace("[environments.preview]", "[environments.prod]")
        self.assertEqual(decision(renamed, REVIEWERS, set()), "prod is not explicitly public")
        missing = SAMPLE.replace('[environments.preview]\naccess_mode = "accounts"', "")
        self.assertEqual(decision(missing, REVIEWERS, set()), "missing preview restriction")

    def test_members(self):
        self.assertEqual(decision(SAMPLE, None, set()), "unknown membership")
        self.assertEqual(decision(SAMPLE, REVIEWERS, None), "unknown membership")
        self.assertEqual(decision(SAMPLE, set(), REVIEWERS), "no active reviewer")
        for active, invited in [(REVIEWERS | {"customer"}, set()), (REVIEWERS, {"customer"})]:
            self.assertEqual(decision(SAMPLE, active, invited), "unexpected member or invitation")


if __name__ == "__main__":
    unittest.main(verbosity=2)
