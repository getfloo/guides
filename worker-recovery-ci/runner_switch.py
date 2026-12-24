"""Exercise one label change on the bundled template. Never edit a live workflow."""
from pathlib import Path
import difflib
import sys

BASE = Path(__file__).with_name("trial.yml")
OLD = b"    runs-on: ubuntu-24.04\n"
NEW = b"    runs-on: floo-2vcpu-ubuntu-2404\n"


def replace_label(source, original, replacement):
    prefix, sep, job = source.partition(b"\n  recovery:\n")
    if not sep or job.count(original) != 1 or prefix.count(OLD) != 1:
        raise ValueError("expected the bundled two-job layout")
    return prefix + sep + job.replace(original, replacement, 1)


def verify(source, candidate):
    if candidate != replace_label(source, OLD, NEW):
        raise ValueError("expected only the recovery job's runner to change")
    if replace_label(candidate, NEW, OLD) != source:
        raise ValueError("rollback changed the original workflow")


def main():
    original = BASE.read_bytes()
    trial = replace_label(original, OLD, NEW)
    verify(original, trial)
    for wrong in (original.replace(OLD, NEW),
                  trial.replace(b"Postgres worker recovery", b"new check"),
                  trial.replace(b"contents: read", b"contents: write"),
                  trial.replace(NEW, b"    runs-on: [ubuntu-24.04, floo-2vcpu-ubuntu-2404]\n")):
        try:
            verify(original, wrong)
        except ValueError:
            continue
        raise AssertionError("accepted an extra change")
    if len(sys.argv) == 2:
        with Path(sys.argv[1]).open("xb") as dest:
            dest.write(trial)
    elif len(sys.argv) != 1:
        raise SystemExit("usage: python3 runner_switch.py [new-file.yml]")
    print("".join(difflib.unified_diff(original.decode().splitlines(True),
                                      trial.decode().splitlines(True),
                                      "baseline", "candidate", n=1)), end="")
    print("PASS: one label changed, four bad edits rejected, byte-identical rollback")


if __name__ == "__main__":
    main()
