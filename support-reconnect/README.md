# Recover a support dashboard after the socket closes

Run from the repository root with [uv](https://docs.astral.sh/uv/).

```bash
uv run support-reconnect/check.py
```

The script installs the pinned WebSocket library on first use. It opens two successive listeners on the loopback interface and removes its temporary SQLite database at exit. No Floo account is required.

| What happens | Check |
|---|---|
| The first listener stops while the tab shows event 1 | The client observes close code 1001. |
| Two updates commit while the tab is offline | The second listener reads events 2 and 3 from the reopened database. |
| Event 4 commits between the first read and the next wait | A pending refresh wakes the client. Replaying from cursor 1 applies no duplicate. |
| No hint arrives for event 5 | A bounded wait triggers a new read. The 250 ms timeout keeps the test short. |
| The rep loses access while still connected | The next read closes with 1008 before event 6 reaches the tab. The client clears the view. |

The client reconnects explicitly to a different local port. A deployed client reconnects to its public address with backoff and jitter. The single in-memory signal models one subscriber. Multiple services need a shared notification path or periodic reads from the persisted cursor.

The fixture fixes the rep and ticket IDs, simulates an access change and skips browser sign-in. It tests neither the hosted gateway nor production Postgres. For per-ticket ordering, access checks and expired cursors, see [Recover missed support ticket updates](https://getfloo.com/docs/guides/recover-missed-ticket-updates).
