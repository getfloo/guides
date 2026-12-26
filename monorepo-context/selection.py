"""Compare changed Node output with the tracked trees inside 12 build contexts."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest


ROOT = {"invoice", "quote", "catalog"}
IMPORTERS = {"invoice", "quote"}
SERVICES = sorted(ROOT | {f"local{i}" for i in range(9)})


def write(root, name, text):
    file = root / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text + "\n")


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True, env={
        "HOME": str(root.parent), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1"
    }).strip()


def commit(root, label):
    git(root, "add", ".")
    git(root, "-c", "user.name=Example", "-c", "user.email=test@example.invalid",
        "commit", "-qm", label)
    return git(root, "rev-parse", "HEAD")


def setup(root):
    root.mkdir()
    git(root, "init", "-q")
    write(root, "packages/tax/index.js", "module.exports = 7;")
    config = ["[app]", 'name = "tax-workspace"', 'access_mode = "accounts"']
    for name in SERVICES:
        path = "apps/" + name
        config.extend([f"[services.{name}]", 'type = "worker"', f'path = "{path}"'])
        if name in ROOT:
            config.append(f'dockerfile = "{path}/Dockerfile"')
        program = ("console.log(require('../../packages/tax'));" if name in IMPORTERS
                   else f"console.log('{name}');")
        write(root, path + "/main.js", program)
        copy = f"COPY {path} apps/{name}" if name in ROOT else f"COPY . apps/{name}"
        if name in IMPORTERS:
            copy += "\nCOPY packages/tax packages/tax"
        write(root, path + "/Dockerfile",
              f'FROM node:22-alpine\nWORKDIR /app\n{copy}\nCMD ["node", "{path}/main.js"]')
    write(root, "floo.app.toml", "\n".join(config))
    commit(root, "baseline")


def trees(root):
    services = tomllib.loads((root / "floo.app.toml").read_text())["services"]
    return {name: git(root, "rev-parse", "HEAD:" + ("" if cfg.get("dockerfile") else cfg["path"]))
            for name, cfg in services.items()}


def output(root):
    # Execute each program in its own process, without a package install.
    return {s: subprocess.check_output(["node", f"apps/{s}/main.js"], cwd=root, text=True,
                                      env={"PATH": os.environ["PATH"]}).strip()
            for s in SERVICES}


def changed(before, after):
    return {k for k in before if before[k] != after[k]}


class Selection(unittest.TestCase):
    def test_shared_and_local_edits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            setup(root)
            base, original = trees(root), output(root)
            write(root, "packages/tax/index.js", "module.exports = 9;")
            self.assertEqual(base, trees(root))  # the local edit has no commit yet
            commit(root, "change tax")
            shared, programs = trees(root), output(root)
            self.assertEqual(changed(original, programs), IMPORTERS)
            self.assertEqual({programs[k] for k in IMPORTERS}, {"9"})
            self.assertEqual(changed(base, shared), ROOT)
            print("tax edit: 2 changed outputs, 3 changed input trees, 9 unchanged")
            write(root, "apps/local0/main.js", "console.log('local change');")
            commit(root, "one local service")
            self.assertEqual(changed(programs, output(root)), {"local0"})
            self.assertEqual(changed(shared, trees(root)), ROOT | {"local0"})
            print("local0 edit: 1 changed output, 4 changed input trees")

    def test_narrowing_an_importer_loses_its_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            setup(root)
            isolated = Path(tmp) / "narrow/apps/invoice"
            shutil.copytree(root / "apps/invoice", isolated)
            result = subprocess.run(["node", "main.js"], cwd=isolated,
                                    env={"PATH": os.environ["PATH"]}, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Cannot find module '../../packages/tax'", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
