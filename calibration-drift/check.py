"""Compare a synthetic calibration CSV with per-instrument tolerances."""
import csv
from decimal import Decimal
import io

raw = """instrument,reference,measured,tolerance,unit
A,3.00,3.01,0.02,V
B,3.00,3.03,0.02,V
C,2.00,1.98,0.02,V
D,2.00,1.96,0.02,V
E,2.00,,0.02,V
"""

results = []
seen = set()
for row in csv.DictReader(io.StringIO(raw)):
    instrument = row["instrument"]
    assert instrument not in seen
    seen.add(instrument)
    assert row["unit"] == "V"
    tolerance = Decimal(row["tolerance"])
    assert tolerance > 0
    if not row["measured"]:
        results.append((instrument, None))
        continue
    delta = Decimal(row["measured"]) - Decimal(row["reference"])
    if abs(delta) > tolerance:
        results.append((instrument, delta))

assert results == [("B", Decimal("0.03")), ("D", Decimal("-0.04")), ("E", None)]
print("B and D exceeded tolerance; E missing; exact-threshold reading C stayed in bounds.")
