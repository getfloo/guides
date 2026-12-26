# Rotate a scoped key with overlap

Run `python3 rotate-scoped-key/check.py` from the repo root. Two fake read keys overlap briefly. Both can read, neither can write, and the new key stays valid after retiring the old one. No key is issued to a real service.

## Can two integrations spend the same customer's last three units?

Run `python3 -B rotate-scoped-key/allowance.py` from the repository root
with Python 3.11+ on macOS or Linux. No account, API key or database setup.

A local minute counter admits two requests and rejects the third. A
second key, another counter and the next minute each admit another call.
Two consumers of customer A then race for a single export allowance on
separate SQLite connections. Only one queues a job. Customer B can still
queue its own export. The tests also change keys, cross a month boundary,
reject conflicting retries and force an insert failure after reservation.

The temporary database serializes writes. In a service, share the ledger
across instances, derive the month and cost on the server and use verified
consumer identity. Enforce each job's maximum before treating units as
a spending bound. These synthetic units exclude request overhead. This
test makes no gateway or billing calls. See [customer allowances](https://getfloo.com/docs/guides/budget-controls#customer-allowance).
