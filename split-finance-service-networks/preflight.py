"""Check one fixed hosting layout offline. Never install or deploy the sample."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib

SAMPLE = Path(__file__).with_name("sample.toml").read_text()


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def check_layout(raw, resolved):
    """App-specific policy in addition to the CLI's service resolution."""
    config = tomllib.loads(raw)
    services = {s["name"]: (s["ingress"], s["port"]) for s in resolved}
    require(services == {"web": ("public", 8080), "ledger": ("internal", 9000)},
            "wrong ingress or service port")
    require(config["app"]["access_mode"] == "accounts" and "environments" not in config,
            "unexpected access policy")
    net = config["network"]["tailscale"]
    require(net["auth_key_secret"] == "TAILSCALE_AUTHKEY", "unexpected secret reference")
    require(net["forward"] == ["db.example.internal:5432"], "unexpected database target")


def run():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo = root / "app"
        (repo / "api").mkdir(parents=True)
        (repo / "floo.app.toml").write_text(SAMPLE)
        # Parsing fixtures only. No application image is built.
        (repo / "Dockerfile").write_text("FROM scratch\nEXPOSE 8080\n")
        (repo / "api/Dockerfile").write_text("FROM scratch\nEXPOSE 9000\n")
        env = dict(PATH=os.environ["PATH"], HOME=tmp, GIT_CONFIG_NOSYSTEM="1",
                   FLOO_CONFIG_DIR=str(root / ".floo"), FLOO_NO_UPDATE_CHECK="1",
                   FLOO_API_URL="http://127.0.0.1:1")

        def call(*cmd):
            return subprocess.check_output(cmd, cwd=repo, env=env, timeout=30, text=True)

        call("git", "init", "-q")
        call("git", "add", "Dockerfile", "api/Dockerfile", "floo.app.toml")
        call("git", "-c", "user.name=Sample", "-c", "user.email=test@example.invalid",
             "commit", "-qm", "Sample only")
        data = json.loads(call("floo", "deploy", "--preflight", "--env", "prod", "--json"))["data"]
        require(data["valid"] and data["deploy_plan"]["code"] == "NOT_AUTHENTICATED",
                "expected a signed-out local plan")
        resolved = data["services"]
        check_layout(SAMPLE, resolved)
        print("Local plan only. Web public, ledger internal. Signed out.")
        # Mutate copies of the plan or manifest to exercise our separate policy.
        exposed = [dict(s, ingress="public") for s in resolved]
        for raw, plan, reason in [
            (SAMPLE, exposed, "wrong ingress or service port"),
            (SAMPLE.replace('"accounts"', '"public"'), resolved, "unexpected access policy"),
            (SAMPLE.replace("AUTHKEY", "OTHER"), resolved, "unexpected secret reference"),
            (SAMPLE.replace("5432", "9000"), resolved, "unexpected database target"),
        ]:
            try:
                check_layout(raw, plan)
            except RuntimeError as error:
                require(str(error) == reason, str(error))
            else:
                raise RuntimeError("accepted " + reason)
        print("Sample policy rejected four changes. No network path tested.")


if __name__ == "__main__":
    run()
