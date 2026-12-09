"""Find synthetic position pricing inputs that lack unambiguous same-day prices."""
from collections import Counter

positions = [("A", "2026-11-30"), ("B", "2026-11-30"), ("C", "2026-11-30")]
prices = [("A", "2026-11-30"), ("A", "2026-11-30"),
          ("B", "2026-11-28"), ("C", "2026-11-30")]
counts = Counter(prices)
issues = []
for symbol, as_of in positions:
    match = counts[(symbol, as_of)]
    if match > 1:
        issues.append((symbol, "duplicate_exact_price"))
    elif not match:
        issues.append((symbol, "missing_as_of_price"))
assert issues == [("A", "duplicate_exact_price"), ("B", "missing_as_of_price")]
print("A has two exact-date inputs; B lacks its as-of date; C is ready.")
