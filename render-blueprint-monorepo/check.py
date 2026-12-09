"""Validate Floo config offline and execute both mapped start commands."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory
import tomllib
from urllib.request import urlopen

root = Path(__file__).resolve().parent
floo = shutil.which("floo")
assert floo, "install the Floo CLI first"
with TemporaryDirectory() as temp:
    copy = Path(temp) / "app"
    shutil.copytree(root, copy)
    subprocess.run([floo, "deploy", "--preflight", "--json"], cwd=copy, check=True,
                   env={"PATH": os.defpath, "HOME": temp, "FLOO_CONFIG_DIR": temp},
                   capture_output=True, text=True, timeout=10)
    cfg = tomllib.loads((copy / "floo.app.toml").read_text())["services"]
    assert [(n, cfg[n]["type"]) for n in ("web", "worker")] == [("web","web"),("worker","worker")]
    web = cfg["web"]
    env = {**os.environ, "PORT": "0", "BIND_HOST": "127.0.0.1"}
    with subprocess.Popen(shlex.split(web["command"]), cwd=copy / web["path"],
                          env=env, stdout=subprocess.PIPE, text=True) as proc:
        try:
            assert proc.stdout
            port = int(proc.stdout.readline())
            with urlopen(f"http://127.0.0.1:{port}", timeout=2) as reply:
                assert reply.read() == b"blueprint replay"
        finally:
            proc.terminate()
            proc.wait(timeout=5)
    worker = cfg["worker"]
    output = subprocess.check_output(shlex.split(worker["command"]), cwd=copy / worker["path"],
                                     text=True, timeout=5)
    assert output.strip() == "synthetic worker ran"
print("Offline preflight passed; web route and mapped worker both ran locally.")
