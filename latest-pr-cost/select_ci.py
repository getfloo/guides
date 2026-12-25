"""Conservative example for two prose files that do not feed the build."""
import re
import subprocess
import sys

PROSE = {b"docs/glossary.md", b"docs/faq.md"}


def classify(event, base, head, repo="."):
    """Only edits to existing, non-executable regular files can qualify."""
    if event != "pull_request" or base == head:
        return "full"
    if not all(re.fullmatch(r"[0-9a-f]{40}", oid) for oid in (base, head)):
        return "full"

    def git(*args):
        return subprocess.check_output(
            ["git", "--no-replace-objects", *args], cwd=repo,
            stderr=subprocess.PIPE, timeout=15,
        )

    try:
        for oid in (base, head):
            if git("cat-file", "-t", oid) != b"commit\n":
                return "full"
        # A stale branch gets the whole suite, even if the diff looks small.
        git("merge-base", "--is-ancestor", base, head)
        raw = git("diff-tree", "-r", "--raw", "-z", "--no-commit-id",
                  "--no-abbrev", "--no-renames", "--ignore-submodules=none",
                  base, head, "--")
    except (OSError, subprocess.SubprocessError):
        return "full"

    fields = raw.split(b"\0")
    if len(fields) < 3 or len(fields) % 2 == 0 or fields[-1] != b"":
        return "full"
    for meta, path in zip(fields[::2], fields[1::2]):
        if path not in PROSE or not re.fullmatch(
            rb":100644 100644 [0-9a-f]{40} [0-9a-f]{40} M", meta
        ):
            return "full"
    return "docs"


def gate(event, classifier, plan, suite):
    """Called by a separate, always-evaluated job after both dependencies."""
    if classifier != "success":
        return False
    if event == "pull_request" and plan == "docs":
        return suite == "skipped"
    return event in {"pull_request", "merge_group"} and plan == "full" and suite == "success"


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "classify":
        print(classify(*sys.argv[2:]))
    elif len(sys.argv) == 6 and sys.argv[1] == "gate":
        sys.exit(0 if gate(*sys.argv[2:]) else 1)
    else:
        sys.exit("Use classify EVENT BASE HEAD or gate EVENT CLASSIFIER PLAN SUITE")
