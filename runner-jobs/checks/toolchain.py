"""Compare a local runtime contract and the result of a small CI task."""
import csv
import io
import platform
import sys


def verify(system, implementation, version, rows):
    observed = (system, implementation, version)
    if observed != ("Linux", "CPython", "3.12.16"):
        raise ValueError(f"unexpected toolchain: {observed}")
    totals = {}
    for row in csv.DictReader(io.StringIO(rows)):
        key = row["sku"]
        totals[key] = totals.get(key, 0) + int(row["change"])
    if totals != {"A": 17, "B": 8}:
        raise ValueError(f"unexpected output: {totals}")


data = "sku,change\nA,20\nB,8\nA,-3\n"
if __name__ == "__main__":
    actual = (platform.system(), platform.python_implementation(), platform.python_version())
    try:
        verify(*actual, data)
    except ValueError as exc:
        sys.exit(str(exc))
    for version, rows, reason in [("3.12.15", data, "toolchain"),
                                  (actual[2], data.replace("-3", "-2"), "output")]:
        try:
            verify(actual[0], actual[1], version, rows)
        except ValueError as exc:
            if reason not in str(exc):
                raise
        else:
            sys.exit(f"missed {reason} drift")
    print(*actual, "A=17 B=8, rejected patch and output drift")
