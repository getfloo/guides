# /// script
# requires-python = ">=3.11"
# dependencies = ["websockets==15.0.1"]
# ///
"""One synthetic ticket, one dashboard tab and two successive listeners."""

import asyncio
import json
import sqlite3
import tempfile
from contextlib import asynccontextmanager, closing
from pathlib import Path

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosedError


def update(db, status):
    with db:
        db.execute("INSERT INTO events(status) VALUES (?)", (status,))


@asynccontextmanager
async def listener(db):
    # One subscriber. In a fleet, notify every instance and poll for missed hints.
    changed = asyncio.Event()

    async def handle(socket):
        # In this fixture the signed-in rep is always 7. Clients supply only a cursor.
        await socket.send("subscribed")
        async for request in socket:
            if not db.execute("SELECT 1 FROM readers WHERE rep = 7").fetchone():
                await socket.close(1008, "access revoked")
                return
            if request == "wait":
                # Keep the wait bounded even when a notification goes missing.
                try:
                    await asyncio.wait_for(changed.wait(), timeout=0.25)
                    changed.clear()
                    hint = "refresh"
                except TimeoutError:
                    hint = "poll"
                await socket.send(hint)  # No ticket contents in the hint.
                continue
            rows = db.execute(
                "SELECT seq, status FROM events WHERE seq > ? ORDER BY seq",
                (int(request),),
            ).fetchall()
            await socket.send(json.dumps(rows))

    async with serve(handle, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        yield f"ws://127.0.0.1:{port}", changed


async def replay(path):
    view = {}

    async def read(ws, after):
        await ws.send(str(after))
        for seq, status in json.loads(await ws.recv()):
            if seq > max(view, default=0):
                assert seq == len(view) + 1
                view[seq] = status

    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE events(seq INTEGER PRIMARY KEY, status TEXT);
            CREATE TABLE readers(rep INTEGER PRIMARY KEY);
            INSERT INTO readers VALUES (7);
        """)
        update(db, "open")
        async with listener(db) as (url, _):
            ws = await connect(url, proxy=None)
            assert await ws.recv() == "subscribed"
            await read(ws, 0)
            assert view == {1: "open"}
        # The listener stopped with an open connection.
        await ws.wait_closed()
        assert ws.close_code == 1001
        update(db, "assigned")
        update(db, "investigating")

    with closing(sqlite3.connect(path)) as db:
        async with listener(db) as (url, changed):
            async with connect(url, proxy=None) as ws:
                assert await ws.recv() == "subscribed"
                await read(ws, max(view))
                assert list(view.values()) == ["open", "assigned", "investigating"]

                # Commit between catch-up and the next wait. A subscription
                # created only after the read could miss this notification.
                update(db, "resolved")
                changed.set()
                await ws.send("wait")
                assert await ws.recv() == "refresh"
                await read(ws, max(view))
                await read(ws, 1)  # Retry with an older cursor.
                assert list(view.values()) == ["open", "assigned", "investigating", "resolved"]
                print("Reconnected after 1. Applied 2, 3 and 4 once.")

                # No notification for event 5. The fallback read still sees it.
                update(db, "reopened")
                await ws.send("wait")
                assert await ws.recv() == "poll"
                await read(ws, max(view))
                assert view[5] == "reopened"
                print("Recovered event 5 without a notification.")

                with db:
                    db.execute("DELETE FROM readers WHERE rep = 7")
                update(db, "escalated")
                try:
                    await read(ws, max(view))
                except ConnectionClosedError as exc:
                    assert exc.rcvd is not None and exc.rcvd.code == 1008
                    view.clear()
                else:
                    raise AssertionError("revoked reader received a page")
                assert not view
                print("Access revoked. Event 6 withheld and local view cleared.")


async def main():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    with tempfile.TemporaryDirectory() as tmp:
        async with asyncio.timeout(10):
            await replay(Path(tmp) / "tickets.db")


if __name__ == "__main__":
    asyncio.run(main())
