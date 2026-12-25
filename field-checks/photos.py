"""Replay one offline photo correction. Synthetic IDs, bytes and one authorized owner."""

from hashlib import sha256
from pathlib import Path
import tempfile

from db import check, postgres, sql


def digest(data):
    return sha256(data).hexdigest()


def save(folder, data):
    key = digest(data)
    path = folder / key
    try:
        with path.open("xb") as f:
            f.write(data)
    except FileExistsError:
        check(path.read_bytes() == data, "stored bytes differ")
    return key


def verified(folder, key):
    path = folder / key
    return path.is_file() and digest(path.read_bytes()) == key


def run(db, folder):
    sql(db, """
        CREATE TABLE visits(id int PRIMARY KEY, rev int NOT NULL);
        INSERT INTO visits VALUES (7,0);
        CREATE TABLE photos(
            visit int REFERENCES visits, op int, rev int, digest text NOT NULL,
            PRIMARY KEY(visit,op), UNIQUE(visit,rev));
        CREATE FUNCTION attach(op_id int, base int, object_key text)
        RETURNS text LANGUAGE plpgsql AS $$
        DECLARE prior photos%ROWTYPE;
        BEGIN
            PERFORM 1 FROM visits WHERE id=7 FOR UPDATE;
            SELECT * INTO prior FROM photos WHERE visit=7 AND op=op_id;
            IF FOUND THEN
                IF prior.digest <> object_key OR prior.rev <> base+1 THEN
                    RETURN 'conflict';
                END IF;
                RETURN 'replay ' || prior.rev;
            END IF;
            UPDATE visits SET rev=rev+1 WHERE id=7 AND rev=base;
            IF NOT FOUND THEN RETURN 'stale'; END IF;
            INSERT INTO photos VALUES (7,op_id,base+1,object_key);
            RETURN 'saved ' || (base+1);
        END $$;
    """)

    def attach(op, base, data):
        key = digest(data)
        if not verified(folder, key):
            return "repair"
        # Only integer fixture IDs and an internally computed hex digest enter SQL.
        return sql(db, f"SELECT attach({int(op)},{int(base)},'{key}');")

    def current():
        rev, key = sql(db, """
            SELECT v.rev,p.digest FROM visits v
            JOIN photos p ON p.visit=v.id AND p.rev=v.rev WHERE v.id=7;
        """).split("|")
        return rev if verified(folder, key) else "repair"

    first, second = b"camera-A", b"camera-B"
    save(folder, first)  # client stops after copying bytes, before metadata commit
    check(sql(db, "SELECT count(*) FROM photos") == "0", "orphan became visible")
    save(folder, first)
    check(attach(41, 0, first) == "saved 1", "first correction failed")
    # Lose the receipt. A second inspector has already corrected the visit.
    second_key = save(folder, second)
    check(attach(42, 1, second) == "saved 2", "second correction failed")
    check(attach(41, 0, first) == "replay 1", "original receipt lost")
    check(attach(41, 0, second) == "conflict", "same ID replaced bytes")
    check(attach(41, 1, first) == "conflict", "same ID changed base")
    check(attach(43, 1, first) == "stale", "stale write won")
    check(current() == "2", "old receipt changed current photo")
    print("replayed revision 1, current revision 2, two conflicting retries rejected")

    # Fault injection only. Never replace a stored file with new content at the same key.
    path = folder / second_key
    path.write_bytes(b"camera-X")
    check(current() == "repair", "same-size corruption served")
    check(attach(42, 1, second) == "repair", "corrupt replay acknowledged")
    path.unlink()
    check(current() == "repair", "missing object served")
    save(folder, second)
    check(attach(42, 1, second) == "replay 2", "repaired object not recognized")
    check(current() == "2" and sql(db, "SELECT count(*) FROM photos") == "2",
          "repair created another revision")
    print("damaged and missing bytes blocked, identical repair retained two revisions")


if __name__ == "__main__":
    with postgres() as db, tempfile.TemporaryDirectory() as tmp:
        run(db, Path(tmp))
