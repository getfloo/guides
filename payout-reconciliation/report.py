"""Reconcile synthetic transaction allocations against deposits in one currency."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path


def read_csv(path):
    with path.open(newline="") as source:
        return list(csv.DictReader(source))


def reconcile(transactions, deposits):
    orders = defaultdict(int)
    seen_transactions = set()
    deposit_by_payout = {}
    for row in deposits:
        payout = row["payout_id"]
        if not payout or payout in deposit_by_payout:
            raise ValueError(f"invalid or duplicate payout ID: {payout!r}")
        deposit_by_payout[payout] = int(row["cents"])

    for row in transactions:
        payout, tx, order = (row[k] for k in ("payout_id", "transaction_id", "order_id"))
        if not payout or not tx or not order:
            raise ValueError("each transaction needs a payout, transaction and order ID")
        if tx in seen_transactions:
            raise ValueError(f"duplicate transaction ID: {tx}")
        seen_transactions.add(tx)
        kind, cents = row["type"], int(row["cents"])
        if (kind == "capture" and cents > 0) or (kind in {"fee", "refund"} and cents < 0):
            orders[(payout, order)] += cents
        else:
            raise ValueError(f"unexpected transaction type or sign: {tx}")

    totals = defaultdict(int)
    for (payout, _), cents in orders.items():
        totals[payout] += cents
    rows = []
    for payout in sorted(set(totals) | set(deposit_by_payout)):
        calculated = totals.get(payout)
        deposited = deposit_by_payout.get(payout)
        delta = calculated - deposited if calculated is not None and deposited is not None else None
        rows.append((payout, calculated, deposited, delta))
    return sorted(orders.items()), rows


def main():
    fixture = Path(__file__).resolve().parent / "fixtures"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transactions", type=Path, default=fixture / "transactions.csv")
    parser.add_argument("--deposits", type=Path, default=fixture / "deposits.csv")
    args = parser.parse_args()
    try:
        orders, payouts = reconcile(read_csv(args.transactions), read_csv(args.deposits))
    except (OSError, ValueError, KeyError, csv.Error) as error:
        parser.exit(2, f"Invalid input: {error}\n")
    print("payout,order,allocated_cents")
    for (payout, order), cents in orders:
        print(f"{payout},{order},{cents}")
    print("payout,calculated_cents,deposited_cents,difference_cents")
    for row in payouts:
        print(",".join("MISSING" if value is None else str(value) for value in row))
    return int(any(delta != 0 for _, _, _, delta in payouts))


if __name__ == "__main__":
    raise SystemExit(main())
