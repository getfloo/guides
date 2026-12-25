"""Local customer hostname handoff. No DNS, sign-in or Floo API calls."""

import argparse
import json
import sqlite3
import sys


def ready(document, hostname, service):
    if not isinstance(document, dict) or document.get("success") is not True:
        return False
    row = document.get("data")
    return (
        isinstance(row, dict)
        and row.get("hostname") == hostname
        and row.get("service_name") == service
        and row.get("verified") is True
        and row.get("ssl_status") == "active"
        and row.get("status") == "active"
    )


def replay():
    host = "reports.example.com"
    active = dict(hostname=host, service_name="web", verified=True,
                  ssl_status="active", status="active")

    def snapshot(**changes):
        return {"success": True, "data": {**active, **changes}}

    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE assignment(host TEXT PRIMARY KEY, customer TEXT,
            challenge TEXT UNIQUE, expires INTEGER, live INTEGER DEFAULT 0);
        CREATE TABLE members(person TEXT, customer TEXT, PRIMARY KEY(person,customer));
        INSERT INTO members VALUES ('ada','A'), ('bea','B');
    """)

    def enroll(customer, challenge, expires):
        # A trusted operator starts each assignment with access closed.
        with db:
            db.execute("INSERT INTO assignment(host,customer,challenge,expires) VALUES(?,?,?,?)",
                       (host, customer, challenge, expires))

    def activate(document, customer, observed, now):
        # observed stands in for the server's own DNS lookup, never a client field.
        if not ready(document, host, "web"):
            return False
        with db:
            return db.execute("""
                UPDATE assignment SET live=1, challenge=NULL
                WHERE host=? AND customer=? AND challenge=? AND expires>? AND live=0
            """, (host, customer, observed, now)).rowcount == 1

    def dashboard(public_host, person):
        # Inputs model the gateway's hostname and the signed-in identity.
        return db.execute("""
            SELECT customer FROM assignment JOIN members USING(customer)
            WHERE host=? AND person=? AND live=1
        """, (public_host.lower(), person)).fetchone()

    enroll("A", "first", 100)
    assert dashboard(host, "ada") is None
    for bad in [snapshot(status="pending"), snapshot(ssl_status="pending"),
                snapshot(verified=False), snapshot(hostname="elsewhere.example.com"),
                snapshot(service_name="other"), {"success": False}, {}]:
        assert not activate(bad, "A", "first", 10)
    assert activate(snapshot(), "A", "first", 10)
    assert not activate(snapshot(), "A", "first", 11)
    assert dashboard(host, "ada") == ("A",)
    assert dashboard(host, "bea") is None
    assert dashboard("unknown.example.com", "ada") is None
    print("A opened only after both checks passed.")

    with db:
        db.execute("DELETE FROM assignment WHERE host=?", (host,))
    assert dashboard(host, "ada") is None
    enroll("B", "second", 200)
    # The same healthy TLS and routing snapshot can accompany a new assignment.
    assert not activate(snapshot(), "A", "first", 110)
    assert not activate(snapshot(), "B", "first", 110)
    assert dashboard(host, "bea") is None
    print("The old proof could not open B.")

    assert activate(snapshot(), "B", "second", 120)
    assert dashboard(host, "ada") is None
    assert dashboard(host.upper(), "bea") == ("B",)
    with db:
        db.execute("DELETE FROM members WHERE person='bea'")
    assert dashboard(host, "bea") is None
    assert db.execute("SELECT challenge FROM assignment").fetchone() == (None,)
    with db:
        db.execute("DELETE FROM assignment WHERE host=?", (host,))
    enroll("A", "third", 300)
    assert not activate(snapshot(), "A", "first", 290)
    assert not activate(snapshot(), "A", "third", 300)
    assert dashboard(host, "ada") is None
    print("Only B opened. Removing membership denied the next read.")
    db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status", nargs=2, metavar=("HOST", "SERVICE"))
    args = parser.parse_args()
    if args.status:
        try:
            ok = ready(json.load(sys.stdin), *args.status)
        except (ValueError, TypeError):
            ok = False
        print("Domain ready. Check the customer assignment separately." if ok
              else "Hold. Check the hostname, service, verification and both statuses.")
        sys.exit(0 if ok else 1)
    if not __debug__:
        sys.exit("Run with assertions enabled.")
    replay()
