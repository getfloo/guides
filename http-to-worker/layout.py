"""Check the connector's layout offline. The sample images are parsing fixtures."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest

SAMPLE = Path(__file__).with_name("connector.toml").read_text()


def preflight(raw):
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "app"
        for name in ("backend", "web"):
            (repo / name).mkdir(parents=True)
            (repo / name / "Dockerfile").write_text("FROM scratch\nEXPOSE 8080\n")
        (repo / "floo.app.toml").write_text(raw)
        env = dict(PATH=os.environ["PATH"], HOME=tmp, GIT_CONFIG_NOSYSTEM="1",
                   FLOO_CONFIG_DIR=str(Path(tmp) / ".floo"), FLOO_NO_UPDATE_CHECK="1",
                   FLOO_API_URL="http://127.0.0.1:1")

        def run(*args, check=True):
            return subprocess.run(args, cwd=repo, env=env, timeout=30, text=True,
                                  capture_output=True, check=check)

        run("git", "init", "-q")
        run("git", "add", "web", "backend", "floo.app.toml")
        run("git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
            "commit", "-qm", "Local fixture")
        result = run("floo", "deploy", "--preflight", "--env", "prod", "--json", check=False)
        return result.returncode, json.loads(result.stdout or result.stderr)


def policy(raw, services):
    """Local requirements for this one layout, independent of deploy validation."""
    config = tomllib.loads(raw)
    expected = {"web": ("web", "public"), "api": ("api", "internal"),
                "importer": ("worker", "internal")}
    if {s["name"]: (s["type"], s["ingress"]) for s in services} != expected:
        return "unexpected ingress or service"
    if any(route.get("service") != "web" for route in config.get("routes", [])):
        return "route outside web"
    if config.get("network", {}).get("static_egress") is not True:
        return "fixed egress required"
    return "inspect runtime evidence"


class Layout(unittest.TestCase):
    def test_private_api_and_worker(self):
        code, report = preflight(SAMPLE)
        self.assertEqual(code, 0)
        data = report["data"]
        self.assertTrue(data["valid"])
        self.assertEqual(data["deploy_plan"]["code"], "NOT_AUTHENTICATED")
        self.assertEqual(policy(SAMPLE, data["services"]), "inspect runtime evidence")
        handles = {s["service"]: [m["handle"] for m in s["managed"]]
                   for s in data["env_injection_plan"]["services"]}
        self.assertEqual(handles, {"web": [], "api": ["postgres"], "importer": ["postgres"]})
        worker, = (s for s in data["runtime_plan"] if s["service"] == "importer")
        self.assertEqual(worker["locally_resolved"]["instances"], 1)
        self.assertEqual(worker["cpu_allocation"], "always_allocated")
        job, = data["cron"]
        self.assertEqual((job["service"], job["schedule"], job["timezone"], job["command"]),
                         ("importer", "0 2 * * *", "UTC", "python -m schedule_import"))
        self.assertEqual(policy(SAMPLE.replace("static_egress = true", ""), data["services"]),
                         "fixed egress required")

    def test_public_api_is_valid_but_wrong_for_this_app(self):
        raw = SAMPLE.replace('ingress = "internal"', '')
        code, report = preflight(raw)
        self.assertEqual(code, 0)
        self.assertEqual(policy(raw, report["data"]["services"]), "unexpected ingress or service")

    def test_shared_build_needs_a_worker_command(self):
        code, report = preflight(SAMPLE.replace('command = "python -m queue_worker"', ''))
        self.assertNotEqual(code, 0)
        self.assertEqual(report["error"]["code"], "INVALID_PROJECT_CONFIG")
        self.assertIn("command", report["error"]["message"])

    def test_only_web_can_be_a_route_target(self):
        _, report = preflight(SAMPLE)
        routes = '\n[[routes]]\npath="/"\naccess="public"\nservice="web"\n'
        for name in ("api", "importer"):
            raw = SAMPLE + routes + f'[[routes]]\npath="/lookup"\naccess="public"\nservice="{name}"\n'
            self.assertEqual(policy(raw, report["data"]["services"]), "route outside web")


if __name__ == "__main__":
    unittest.main(verbosity=2)
