"""Compare integer-cent principal and interest from two synthetic formats."""
import csv
import io
import json
from decimal import Decimal

historical = "loan_id,principal_usd,interest_usd\na,79.50,3.70\nb,40.00,1.65\n"
new = '[{"id":"a","p":7950,"i":400},{"id":"c","p":1900,"i":35}]'


def cents(value):
    raw = Decimal(value) * 100
    if raw != raw.to_integral_value():
        raise ValueError("amount has sub-cent precision")
    return int(raw)


left = {r["loan_id"]: (cents(r["principal_usd"]), cents(r["interest_usd"]))
        for r in csv.DictReader(io.StringIO(historical))}
right = {r["id"]: (r["p"], r["i"]) for r in json.loads(new)}

result = []
for loan in sorted(left.keys() | right.keys()):
    if loan not in left:
        result.append((loan, "missing historical"))
    elif loan not in right:
        result.append((loan, "missing new"))
    elif left[loan] != right[loan]:
        result.append((loan, *(b - a for a, b in zip(left[loan], right[loan]))))

assert result == [("a", 0, 30), ("b", "missing new"), ("c", "missing historical")]
print(*result, sep="\n")
