"""Keep a quoted amount stable while a synthetic catalog's price changes."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Quote:
    cents: int
    count: int
    expires: int

catalog = {"widget":1900}
quote = Quote(catalog["widget"],2,60)
catalog["widget"] = 2300


def total(q, now):
    if now >= q.expires:
        raise ValueError("requote")
    return q.cents*q.count


assert total(quote,59) == 3800
replacement = Quote(catalog["widget"],2,100)
assert total(replacement,61) == 4600
try:
    total(quote,60)
except ValueError:
    pass
else:
    raise AssertionError("expired quote charged")
print("Existing quote stayed 3800 cents until expiry; replacement quote is 4600 cents.")
