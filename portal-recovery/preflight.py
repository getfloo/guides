"""Inspect a signed-out CLI plan in an isolated temporary Git repository."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib


def check(plan):
    if not plan["valid"] or plan["deploy_plan"]["code"] != "NOT_AUTHENTICATED":
        raise ValueError("expected a valid signed-out preflight")
    web, = plan["env_injection_plan"]["services"]
    if web["service"] != "web":
        raise ValueError("wrong service")
    keys = {item["handle"]: item["keys"] for item in web["managed"]}
    if set(keys) != {"postgres", "storage:files"}:
        raise ValueError("expected one database and one file store")
    if "DATABASE_URL" not in keys["postgres"] or not {
        "STORAGE_BUCKET_FILES", "STORAGE_S3_REGION_FILES"
    }.issubset(keys["storage:files"]):
        raise ValueError("missing connection settings")


def main():
    sample = Path(__file__).with_name("portal.toml").read_text()
    if tomllib.loads(sample)["app"]["access_mode"] != "accounts":
        raise ValueError("expected App sign-in")
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "app"
        repo.mkdir()
        (repo / "floo.app.toml").write_text(sample)
        (repo / "Dockerfile").write_text("FROM scratch\nEXPOSE 8080\n")
        env = dict(PATH=os.environ["PATH"], HOME=tmp, GIT_CONFIG_NOSYSTEM="1",
                   FLOO_CONFIG_DIR=str(Path(tmp) / ".floo"), FLOO_NO_UPDATE_CHECK="1",
                   FLOO_API_URL="http://127.0.0.1:1")

        def run(*args):
            return subprocess.check_output(args, cwd=repo, env=env, timeout=30, text=True)

        run("git", "init", "-q")
        run("git", "add", "Dockerfile", "floo.app.toml")
        run("git", "-c", "user.name=Sample", "-c", "user.email=test@example.invalid",
            "commit", "-qm", "Temporary parsing fixture")
        plan = json.loads(run("floo", "deploy", "--preflight", "--env", "prod", "--json"))["data"]
        check(plan)
        print("web receives Postgres and Storage connection settings. Placement unverified.")
        plan["env_injection_plan"]["services"][0]["managed"].pop()
        try:
            check(plan)
        except ValueError as error:
            if str(error) != "expected one database and one file store":
                raise
        else:
            raise AssertionError("incomplete plan passed")


if __name__ == "__main__":
    main()
