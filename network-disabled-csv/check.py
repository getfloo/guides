"""Read a synthetic CSV and check only the lab's own local canary."""
import csv
import io
import socket
import sys

ip, expectation = sys.argv[1:]
assert sum(int(r["count"]) for r in csv.DictReader(io.StringIO("count\n3\n4\n"))) == 7
try:
    with socket.create_connection((ip, 8080), timeout=1):
        reachable = True
except OSError:
    reachable = False
assert reachable == (expectation == "reachable")
print(f"Synthetic CSV total 7; local canary {expectation}.")
