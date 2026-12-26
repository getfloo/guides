# Recover a purchase without repeating it

Run any command from the repository root with Docker and Python 3.10+.
Each starts and removes a network-isolated Postgres 17 container. The
tests observe lock waits with `pg_blocking_pids` on two real sessions.
They use synthetic data, with no payment, file transfer or hosted restore.

## Decide a waiting download

```sh
python3 -B purchase-recovery/check.py access
```

[File access after a refund](https://getfloo.com/docs/guides/sell-a-file-and-revoke-access-after-a-refund)
can survive through a separate membership. Every grant writer locks the
buyer first. A reader takes a shared lock, then checks the edition in a
second statement. Under [Read Committed](https://www.postgresql.org/docs/17/transaction-iso.html)
a [volatile function](https://www.postgresql.org/docs/17/xfunc-volatility.html)
gets a fresh snapshot for that check. Rolling back the last revocation
lets a waiting reader through. Committing it denies that reader.
The other buyer keeps access. An earlier authorization can still finish.

## Recover the checkout receipt

```sh
python3 -B purchase-recovery/check.py checkout
```

For [one item from search](https://getfloo.com/docs/guides/search-a-product-catalog),
the server supplies the shop and buyer. Keep the original request key,
SKU and revision across retries. A competing retry waits on the receipt
and returns 500 cents. After repricing, the same receipt still returns
500. A new key with the old revision fails. Confirming the new price
with a fresh key reserves the last unit at 600. A rolled-back attempt
leaves neither a receipt nor a stock change. Keep receipts for the
whole retry window. Increase the revision on every offer change that
invalidates a cart.

## Compare every order line

```sh
python3 -B purchase-recovery/check.py repair
```

[Recover one order](https://getfloo.com/docs/guides/recover-one-postgres-order)
from a second local database. The example trusts an approved snapshot
of a single shop and order. Each line has one item and a price in cents.
All line edits must lock the parent first. Two concurrent repairs insert
one order with two lines. Changing the second SKU leaves the total at
900 cents but forces review. The newer order and the other shop's order
stay unchanged. Before a real repair check deletion records, triggers,
inventory, payment receipts and downstream consumers separately.
