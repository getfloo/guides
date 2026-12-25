"""Compare clean copies of the same pnpm workspace with and without a store."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

SOURCE = Path(__file__).resolve().parent / "pnpm"


def install(path, store, offline, error=None):
    args = ["pnpm", "install", "--frozen-lockfile", "--ignore-scripts",
            "--store-dir", str(store)]
    if offline:
        args.append("--offline")
    start = time.monotonic()
    run = subprocess.run(args, cwd=path, env={**os.environ, "CI": "true"},
                         text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         timeout=120)
    elapsed = time.monotonic() - start
    if error:
        if run.returncode == 0 or error not in run.stdout:
            raise RuntimeError(f"Expected {error}: {run.stdout}")
        print("rejected", error)
        return
    if run.returncode:
        raise RuntimeError(run.stdout)
    report = subprocess.check_output(["node", "packages/report/build.js"], cwd=path)
    print(path.name, "install seconds", round(elapsed, 3), report.decode().strip())
    return report


def main(root):
    def copy(name):
        return shutil.copytree(SOURCE, root / name,
                               ignore=shutil.ignore_patterns("node_modules", ".pnpm-store"))

    for tool in ("node", "pnpm"):
        print(tool, subprocess.check_output([tool, "--version"], text=True, cwd=root).strip())
    print("lock", hashlib.sha256((SOURCE / "pnpm-lock.yaml").read_bytes()).hexdigest())
    install(copy("empty"), root / "empty-store", True, "ERR_PNPM_NO_OFFLINE_TARBALL")
    store = root / "store"
    cold = install(copy("cold"), store, False)
    # Restore only the store. No installed files or build output cross checkouts.
    restored = shutil.copytree(store, root / "restored", symlinks=True)
    warm = install(copy("warm"), restored, True)
    if cold != warm:
        raise RuntimeError("different report from restored store")
    stale = copy("stale")
    manifest = stale / "packages/clock/package.json"
    manifest.write_text(manifest.read_text().replace("2.1.3", "2.1.2"))
    install(stale, restored, True, "ERR_PNPM_OUTDATED_LOCKFILE")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        main(Path(temp).resolve())
