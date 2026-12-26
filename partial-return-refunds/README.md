# Track refunds across partial returns

Two of three hats come back. One is damaged. How many can the shop sell?

From the repository root with Python 3.9+ and SQLite 3.24+:

```bash
python3 partial-return-refunds/inspect_return.py
python3 partial-return-refunds/check.py
```

## Warehouse inspection

`inspect_return.py` starts with four hats available. Five tests use temporary
SQLite files and synthetic events. The shop inspects units independently of
when the buyer gets their money back.

| Event | Change in sellable units |
| --- | ---: |
| Refund confirmed for A, same notification twice | 0 |
| Receive A, mark it damaged | 0 |
| Receive B, refund pending then failed | 0 |
| Accept B for resale | +1 |
| Restart, retry the scan, scan B again with another ID, settle a replacement refund | 0 |

Expect five hats available. A conflicting scan requires review. Acceptance
before receipt fails. A failed stock update rolls back the event and
inspection together so the same scan can succeed on retry.

The example maps each original sale unit to a stable ID. Each event refers
to one unit. For a multi-unit notification, key each fact by source account,
event ID and unit. Never mint another unit ID for a retry. This example uses
one shop and one warehouse with one final inspection per unit.

## Marketplace listing

A separate eBay order replays a successful refund and an automatic relist
before a damaged unit arrives. Local stock stays at four. Reconcile the
listing against inspected stock before allowing another sale.
[eBay's relistItem](https://developer.ebay.com/Devzone/post-order/types/IssueRefundRequest.html)
can request a relist after a successful refund. Leave it off for uninspected
returns. [Stripe refund status](https://docs.stripe.com/refunds) describes
the payment on the shop order. Neither service receives a request here.

## Refund amount

`check.py` checks a separate policy of refunding outbound shipping only
after all items return. Two partial returns refund 3000 item cents and
500 shipping cents total. A repeated event and a second claim for the same
item add no refund.
