# Recover an outbox after a lost acknowledgment

Run `python3 transactional-outbox/check.py` from the repo root. A pending business event survives a failure boundary; repeating delivery produces one recipient row via the stable event ID. No messages or real notifications are sent.
