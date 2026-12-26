# Warehouse backorder boundary

With Python 3 installed, run `python3 warehouse-backorder-boundary/check.py` from the repo root. A depleted location backorders without changing the other warehouse; a valid reservation deducts once. Uses local synthetic data only; no hosted service is contacted. Temporary files and containers are removed.

## What happens when two shops send order 42?

From the repository root, run this with Bash and Docker:

```bash
bash warehouse-backorder-boundary/route.sh
```

The script starts a disposable Postgres 17 container with networking off.
After the first image download, the replay needs no network or accounts.
It uses one SKU, two shops and whole lines. The output columns are site,
on hand, held and available.

```text
East|5|1|4
Small|1|0|1
West|2|0|2
```

East holds two hats for shop A and one for shop B. Both shops sent order
42, line 1. The nightly reimport of A repeats the webhook. A different
quantity under the same key needs review.

The test assumes East confirmed it stopped work on A's assignment.
Small cannot take both hats, so the original hold stays for review.
Moving the hold to West advances the assignment revision. A late East
message cannot consume it. When West ships two, both on-hand and held
fall by two. West still has two available. A second Postgres connection
retries after a lost reply. One parcel remains recorded.

The app owns the reservations in this example. Resolve shop, warehouse
and SKU from trusted records. Reconcile real carrier or warehouse
conflicts before resuming work. A timeout cannot prove a release.
The script tests sequential transactions, with no marketplace or
warehouse API traffic. It does not simulate a physical shipment.
