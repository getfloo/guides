"""Compare synthetic ledger cash movements with an independent statement."""
opening = 100_000
ledger = {"deposit-1": 2500, "transfer-2": -1000, "transfer-3": -700}
statement = {"deposit-1": 2500, "transfer-2": -950, "credit-4": 100}
exceptions = []
for key in sorted(ledger.keys() | statement.keys()):
    if key not in ledger:
        exceptions.append((key, "ledger_missing"))
    elif key not in statement:
        exceptions.append((key, "statement_missing"))
    elif ledger[key] != statement[key]:
        exceptions.append((key, statement[key] - ledger[key]))
assert exceptions == [("credit-4", "ledger_missing"), ("transfer-2", 50),
                      ("transfer-3", "statement_missing")]
assert opening + sum(ledger.values()) == 100_800
assert opening + sum(statement.values()) == 101_650
assert (sum(statement.values()) - sum(ledger.values())) == 850
print("Ledger close 100800 cents; statement close 101650 cents; 3 unmatched or changed movements.")
