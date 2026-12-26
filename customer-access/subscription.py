"""Real Stripe signature verification with synthetic events and mocked reads."""
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import time

import stripe

from db import check, sql

SECRET = secrets.token_hex(32)


def signed(event_id, kind, created, stamp, customer="cus_a"):
    refund = kind == "charge.refunded"
    resource = "ch_old" if refund else ("in_next" if kind == "invoice.payment_failed" else "in_old")
    payload = {
        "id": event_id, "object": "event", "type": kind, "created": created,
        "livemode": False, "data": {"object": {"id": resource, "customer": customer,
                                               "object": "charge" if refund else "invoice"}},
    }
    body = json.dumps(payload).encode()
    digest = hmac.new(SECRET.encode(), str(stamp).encode() + b"." + body, hashlib.sha256)
    return body, f"t={stamp},v1={digest.hexdigest()}"


def verified(body, header):
    event = stripe.Webhook.construct_event(body, header, SECRET)
    check(not event.livemode, "unexpected live event")
    # Only verified synthetic bytes reach psql. Bind parameters in an app.
    return f"SELECT enqueue(convert_from(decode('{body.hex()}','hex'),'UTF8')::jsonb);"


def start(db):
    return sql(db, """UPDATE grants SET attempt=attempt+1 WHERE customer='cus_a'
                      RETURNING wanted,attempt,subscription,plan;""").split("|")


def finish(db, claim, minute, current):
    version, attempt, subscription, plan = claim
    customer, sub, price, active, paid, refunded, start_at, end_at = current
    covered = ((customer, sub, price) == ("cus_a", subscription, plan)
               and active and paid and not refunded and start_at <= minute < end_at)
    until = end_at if covered else "NULL"
    return sql(db, f"SELECT finish_read('cus_a',{version},{attempt},{minute},{until});")


def subscription(db):
    sql(db, Path(__file__).with_name("subscription.sql").read_text())
    now = int(time.time())
    paid = ("cus_a", "sub_a", "basic", True, True, False, 0, 30)
    refunded = ("cus_a", "sub_a", "basic", True, True, True, 0, 30)
    unpaid = ("cus_a", "sub_a", "basic", True, False, False, 30, 60)
    body, header = signed("evt_1", "invoice.paid", now-60, now-2)
    first = verified(body, header)
    status = """SELECT wanted,done,(SELECT count(*) FROM receipts)
                FROM grants WHERE customer='cus_a';"""
    sql(db, "BEGIN;" + first + "ROLLBACK;")
    check(sql(db, status) == "0|0|0", "partial enqueue")
    sql(db, first)  # Commit succeeds, but the HTTP reply is lost.
    duplicate = verified(*signed("evt_1", "invoice.paid", now-60, now-1))
    check(sql(db, duplicate) == "duplicate" and sql(db, status) == "1|0|1", "duplicate work")
    for invalid in [(body + b" ", header), signed("evt_1", "invoice.paid", now-600, now-600)]:
        try:
            verified(*invalid)
        except stripe.SignatureVerificationError:
            continue
        raise AssertionError("invalid signature accepted")
    check(finish(db, start(db), 1, paid) == "t", "missing first check")
    check(sql(db, "SELECT can_open('cus_a',2),can_open('cus_b',2),can_open('cus_a',11);")
          == "t|f|f", "wrong account or stale access")

    slow = start(db)
    refund = verified(*signed("evt_3", "charge.refunded", now-20, now))
    sql(db, refund)
    check(finish(db, start(db), 3, refunded) == "t", "refund not applied")
    check(finish(db, slow, 2, paid) == "f", "old reader reopened access")
    # Older event, different ID and fresh signature. Current facts still say refunded.
    late = verified(*signed("evt_2", "invoice.paid", now-40, now))
    check(sql(db, late) == "queued", "older notification ignored")
    check(sql(db, "SELECT can_open('cus_a',4);") == "f", "event granted access")
    abandoned = start(db)
    check(finish(db, start(db), 4, refunded) == "t", "refresh missed refund")
    check(finish(db, abandoned, 4, paid) == "f", "superseded attempt reopened access")
    check(sql(db, "SELECT can_open('cus_a',4);") == "f", "late paid event reopened access")

    failed = verified(*signed("evt_4", "invoice.payment_failed", now-10, now))
    sql(db, failed)
    check(finish(db, start(db), 30, unpaid) == "t", "renewal refresh failed")
    check(sql(db, "SELECT can_open('cus_a',30);" + status) == "f\n4|4|4", "bad renewal")
    print("5 valid deliveries, 4 receipts, 2 invalid signatures rejected, refund and failed renewal denied")
