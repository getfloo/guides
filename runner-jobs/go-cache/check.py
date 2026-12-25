"""Separate a restored module from compiled objects and successful test results."""

import argparse
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import zipfile

MODULE = "example.org/units"
VERSION = "v1.0.0"


def make_proxy(root, mib):
    versions = root / MODULE / "@v"
    versions.mkdir(parents=True)
    mod = f"module {MODULE}\n\ngo 1.22\n"
    (versions / "list").write_text(VERSION + "\n")
    (versions / f"{VERSION}.info").write_text(json.dumps({
        "Version": VERSION, "Time": "2024-01-01T00:00:00Z"
    }))
    (versions / f"{VERSION}.mod").write_text(mod)
    with zipfile.ZipFile(versions / f"{VERSION}.zip", "w") as out:
        prefix = f"{MODULE}@{VERSION}/"
        out.writestr(prefix + "go.mod", mod)
        out.writestr(prefix + "units.go", "package units\nfunc Total(n int) int { return n * 3 }\n")
        rng = random.Random(7)
        with out.open(prefix + "fixture.bin", "w") as data:
            for _ in range(mib):
                data.write(rng.randbytes(1024 * 1024))


def check(root, mib):
    proxy = root / "proxy"
    make_proxy(proxy, mib)
    src = root / "src"
    src.mkdir()
    (src / "go.mod").write_text(f"module example.org/cart\n\ngo 1.22\n\nrequire {MODULE} {VERSION}\n")
    (src / "cart_test.go").write_text('''package cart
import ("testing"; "fmt"; "example.org/units")
func TestTotal(t *testing.T) {
    for n := 1; n <= 300; n++ {
        t.Run(fmt.Sprintf("cart%d", n), func(t *testing.T) {
            if units.Total(n) != 3*n { t.Fatal(n) }
        })
    }
}
''')
    env = dict(PATH=os.environ["PATH"], HOME=str(root), GOENV="off", GOWORK="off",
               GOTOOLCHAIN="local", GOPROXY=proxy.as_uri(), GOSUMDB="off",
               GOMODCACHE=str(root / "modules"), GOCACHE=str(root / "build"),
               GOFLAGS="-modcacherw", CGO_ENABLED="0")

    def go(*args, fails=False):
        p = subprocess.run(["go", *args], cwd=src, env=env, capture_output=True, text=True)
        if fails:
            if p.returncode == 0 or "GOPROXY=off" not in p.stderr:
                raise RuntimeError("expected an offline module miss: " + p.stderr)
        elif p.returncode:
            raise RuntimeError(p.stdout + p.stderr)
        return p.stdout

    def run(label):
        go("mod", "verify")
        events = go("test", "-mod=readonly", "-count=1", "-json", "./...")
        passed = [e["Test"] for e in map(json.loads, events.splitlines())
                  if e["Action"] == "pass" and "/" in e.get("Test", "")]
        if sorted(passed) != sorted(f"TestTotal/cart{i}" for i in range(1, 301)):
            raise RuntimeError(f"{label}: different tests ran")
        print(label, len(passed), "subtests passed")

    go("mod", "download", "all")
    run("cold")
    env["GOPROXY"] = "off"
    env["GOMODCACHE"] = str(root / "restored")
    go("mod", "download", "all", fails=True)
    print("empty module cache missed offline")
    shutil.copytree(root / "modules", root / "restored", dirs_exist_ok=True)
    env["GOCACHE"] = str(root / "fresh-build")
    run("modules only")
    run("modules and build cache")
    print("module cache bytes", sum(p.stat().st_size for p in (root / "restored").rglob("*")
                                    if p.is_file()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mib", type=int, default=4, choices=range(1, 65))
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder).resolve(), parser.parse_args().mib)
