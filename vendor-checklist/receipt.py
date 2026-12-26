"""A provider accepted one reminder and lost its response. Can the job retry?"""
from pathlib import Path
from check import check, PG19, postgres, sql, race

HERE = Path(__file__).resolve().parent
# This fixture has one requirement per vendor. The contact is frozen on claim.
CLAIM = """INSERT INTO dispatch(vendor,revision,due,recipient)
           SELECT vendor,revision,due,contact FROM eligible
           ON CONFLICT DO NOTHING RETURNING id,recipient;"""


def reconcile(db, lookup):
    for row in sql(db, "SELECT id,recipient FROM dispatch WHERE receipt IS NULL;").splitlines():
        key, recipient = row.split('|')
        evidence = lookup(key)
        if evidence is None or evidence[:2] != (key, recipient):
            continue  # Hold an unknown outcome for review. Never submit on this path.
        sql(db + ['-v', 'key=' + key, '-v', 'person=' + recipient, '-v', 'proof=' + evidence[2]],
            """UPDATE dispatch SET receipt=:'proof'
               WHERE id=:'key' AND recipient=:'person' AND receipt IS NULL;""")


def submit(provider, key, person):
    # The test double records acceptance, then drops the response.
    provider[key] = (key, person, 'receipt-1')
    raise TimeoutError('reply lost')


def run(db):
    check(sql(db, "SHOW server_version_num;") == '190000', 'expected 19.0')
    sql(db, (HERE / 'portal.sql').read_text())
    sql(db, """CREATE TABLE dispatch (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        vendor text NOT NULL, revision int NOT NULL, due date NOT NULL,
        recipient text NOT NULL, receipt text UNIQUE,
        UNIQUE(vendor,revision,due));
        SELECT * FROM enqueue('2027-05-01');""")
    claimed, duplicate = race(db, CLAIM, CLAIM)
    key, person = claimed.split('|')
    check(person == 'Ada' and not duplicate, 'double claim')
    # Only the winning worker calls this fake provider. Simulate a lost reply.
    accepted = {}
    try:
        submit(accepted, key, person)
    except TimeoutError:
        pass
    sql(db, "UPDATE checklist SET contact='Lee'; DELETE FROM access_list WHERE actor='Ada';")
    check(sql(db, 'SELECT contact FROM eligible;') == 'Lee', 'missing replacement')
    pending = "SELECT recipient FROM dispatch WHERE receipt IS NULL;"
    for result in [None, ('other', person, 'wrong'), (key, 'Lee', 'wrong')]:
        reconcile(db, lambda _: result)
        check(sql(db, pending) == 'Ada', 'accepted unrelated receipt')
        check(not sql(db, CLAIM), 'retry addressed to replacement')
    reconcile(db, accepted.get)
    reconcile(db, accepted.get)
    check(sql(db, 'SELECT recipient,receipt FROM dispatch;') == 'Ada|receipt-1', 'wrong receipt')
    check(not sql(db, CLAIM), 'completed notice reclaimed')
    print('One accepted reminder for Ada. Unknown and mismatched replies held. No resend to Lee.')
    sql(db, """UPDATE checklist SET revision=1,state='rejected';
               SELECT * FROM enqueue('2027-05-01');""")
    check(sql(db, CLAIM).split('|')[1:] == ['Lee'], 'new revision suppressed')
    check(not sql(db, CLAIM), 'duplicate new revision')
    print('A separate rejection queued one new reminder for Lee.')


if __name__ == '__main__':
    with postgres(image=PG19) as conn:
        run(conn)
