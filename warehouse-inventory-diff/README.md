# Reconcile inventory counts by warehouse and SKU

Run `python3 warehouse-inventory-diff/check.py` from the repo root. The two local CSV feeds produce one shortfall, one missing expected row, and one missing observation. No external feeds or inventory changes occur.

## Can a handheld scanner keep its TCP protocol?

Run `python3 -B warehouse-inventory-diff/scanner.py` from the repo root
with Python 3.11+ on macOS or Linux. Three tests open loopback listeners
on OS-assigned ports. A synthetic scanner sends one line per connection,
such as `SCAN S7 A2 2` followed by a newline. S7 identifies the scan,
A2 the stock item and 2 the number picked.

- The local HTTP server rejects a raw scan. A bridge accepts it and sends HTTP.
- After commit, the API closes without replying. Restart both listeners
  against the same SQLite file and retry S7. Expect eight units left from
  ten and one receipt. Reusing S7 for a different quantity fails.
- Two distinct scans can pick the same item. Invalid quantities and
  insufficient stock leave both the count and receipts unchanged.

The listeners run in one process. This fixture uses plain HTTP without
authentication on loopback. For real scanners, keep the listener private,
authenticate the bridge over HTTPS and scope scan IDs to the verified
device or warehouse. A device that cannot replay its original ID needs
a durable handoff before acknowledgement. See [scanner ingress](https://getfloo.com/docs/guides/networking#can-handheld-scanners-connect-to-a-fixed-tcp-port).
