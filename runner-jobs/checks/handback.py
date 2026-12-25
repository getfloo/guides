"""Offline review of one private repository's migration and rollback receipts."""
from dataclasses import dataclass, replace
import unittest


@dataclass(frozen=True)
class Receipt:
    commit: str
    run: int
    test_host: str
    other_host: str = "ubuntu-24.04"
    checks: tuple = ("tests:success", "lint:success")
    payload: str = "fixture-17"
    token: tuple = ("contents:read",)
    attempt: int = 1


ORIGINAL = Receipt("before", 40, "ubuntu-24.04")
TRIAL = Receipt("trial", 41, "floo-2vcpu-ubuntu-2404")
BACK = Receipt("revert", 42, "ubuntu-24.04")
EXISTING = frozenset({"other-private-repo"})
CONNECTED = EXISTING | {"trial-repo"}


def review(trial, back, selected_after, disconnect=False):
    # This trial requires two new commits. Job host attribution is supplied by
    # the reviewer from the actual job logs, not inferred from a green check.
    for expected, observed in [(TRIAL, trial), (BACK, back)]:
        if observed.commit != expected.commit or observed.run in (0, ORIGINAL.run):
            raise ValueError("wrong commit or run")
        baseline = replace(ORIGINAL, commit=expected.commit, run=observed.run,
                           attempt=observed.attempt, test_host=expected.test_host)
        if observed != baseline:
            raise ValueError("job, output or workflow permission changed")
    if back.run == trial.run:
        raise ValueError("same workflow run")
    if selected_after != (EXISTING if disconnect else CONNECTED):
        raise ValueError("installation scope")


class Rollback(unittest.TestCase):
    def test_job_and_installation_have_separate_lifetimes(self):
        review(TRIAL, BACK, CONNECTED)
        review(TRIAL, BACK, EXISTING, disconnect=True)
        # A rerun of the correct revert commit can pass.
        review(TRIAL, replace(BACK, attempt=2), CONNECTED)

    def test_wrong_work(self):
        for wrong in (replace(TRIAL, attempt=2), replace(BACK, run=TRIAL.run),
                      replace(BACK, test_host=TRIAL.test_host),
                      replace(BACK, other_host=TRIAL.test_host),
                      replace(BACK, token=("contents:write",)),
                      replace(BACK, checks=("tests:success", "lint:failure")),
                      replace(BACK, payload="different")):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                review(TRIAL, wrong, CONNECTED)

    def test_removing_access_is_a_separate_action(self):
        for wrong in (CONNECTED, frozenset()):
            with self.assertRaisesRegex(ValueError, "installation scope"):
                review(TRIAL, BACK, wrong, disconnect=True)


if __name__ == "__main__":
    unittest.main()
