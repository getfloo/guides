"""Replay shell steps from these reviewed templates in a synthetic local checkout."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

HERE = Path(__file__).resolve().parent
CHECKOUT = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"


def template(file):
    return yaml.load((HERE / file).read_text(), Loader=yaml.BaseLoader)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(PATH=os.environ["PATH"], HOME=tmp.name, GIT_CONFIG_NOSYSTEM="1",
                        GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="Fixture",
                        GIT_COMMITTER_NAME="Fixture", GIT_AUTHOR_EMAIL="test@example.invalid",
                        GIT_COMMITTER_EMAIL="test@example.invalid")
        folder = self.root / "runner-jobs/peak"
        folder.mkdir(parents=True)
        for file in ("plan.py", "test_plan.py"):
            shutil.copyfile(HERE / file, folder / file)

        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.root, env=self.env,
                                           text=True, timeout=10).strip()

        git("init", "-q", "--template=", "-b", "trunk")
        git("add", "runner-jobs")
        git("commit", "-qm", "reviewed revision")
        sha = git("rev-parse", "HEAD")
        self.env.update(GITHUB_SHA=sha, GITHUB_REF="refs/heads/trunk", GITHUB_REF_PROTECTED="true",
                        PRIVATE_REPO="true", IS_FORK="false", DEFAULT_BRANCH="trunk",
                        REVIEWED_SHA=sha, GITHUB_EVENT_NAME="workflow_dispatch")
        self.nightly = template("nightly.yml")
        self.release = template("release-check.yml")

    def run_step(self, step, **values):
        return subprocess.run(["bash", "--noprofile", "--norc", "-e", "-o", "pipefail",
                               "-c", step["run"]], cwd=self.root, env=self.env | values,
                              capture_output=True, text=True, timeout=15)

    def test_separate_jobs(self):
        self.assertEqual(self.nightly["on"], {"schedule": [{"cron": "17 3 * * *"}]})
        self.assertEqual(list(self.release["on"]), ["workflow_dispatch"])
        self.assertEqual(self.release["on"]["workflow_dispatch"]["inputs"]["reviewed_sha"]["required"], "true")
        self.assertNotIn("concurrency", self.release)
        for flow, key, name, label, steps in (
            (self.nightly, "regression", "nightly-regression", "floo-2vcpu-4gib-ubuntu-2404", 2),
            (self.release, "candidate", "release-check", "floo-main-2vcpu-4gib-ubuntu-2404", 3),
        ):
            self.assertEqual(flow["permissions"], {"contents": "read"})
            self.assertEqual(list(flow["jobs"]), [key])
            job = flow["jobs"][key]
            self.assertEqual((job["name"], job["runs-on"]), (name, label))
            self.assertFalse({"permissions", "environment", "uses"} & job.keys())
            self.assertNotIn("secrets.", str(flow).lower())
            self.assertEqual(len(job["steps"]), steps)
            self.assertEqual(job["steps"][-2], {"uses": CHECKOUT, "with": {"persist-credentials": "false"}})

    def test_both_run_the_suite(self):
        scheduled = self.nightly["jobs"]["regression"]["steps"][-1]
        guard, _, tests = self.release["jobs"]["candidate"]["steps"]
        self.assertEqual(self.run_step(guard).returncode, 0)
        for proc in (self.run_step(scheduled, GITHUB_EVENT_NAME="schedule"), self.run_step(tests)):
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("Ran 9 tests", proc.stderr)

    def test_release_rejects_wrong_context(self):
        guard = self.release["jobs"]["candidate"]["steps"][0]
        for override in (dict(GITHUB_REF="refs/tags/v1"), dict(GITHUB_REF="refs/heads/topic"),
                         dict(GITHUB_REF_PROTECTED="false"), dict(REVIEWED_SHA="c" * 40),
                         dict(REVIEWED_SHA="abcd"), dict(GITHUB_EVENT_NAME="schedule"),
                         dict(IS_FORK="true"), dict(PRIVATE_REPO="false")):
            with self.subTest(override=override):
                self.assertNotEqual(self.run_step(guard, **override).returncode, 0)

    def test_wrong_checkout(self):
        job = self.release["jobs"]["candidate"]
        self.assertNotEqual(self.run_step(job["steps"][-1], GITHUB_SHA="d" * 40).returncode, 0)


if __name__ == "__main__":
    unittest.main()
