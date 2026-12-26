"""Exercise the same reservation SQL on two local copies and one shared stock row."""
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "purchase-recovery"))
from check import check, finish, held, postgres, sql, waiting

PG19 = "postgres@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8"
RESERVE = (HERE / "reserve.sql").read_text()


def request(db, key):
    return db + ["-v", "request_id=" + key]


def state(db):
    return sql(db, """SELECT available FROM inventory WHERE sku='WIDGET';
                      SELECT request_id,sku FROM reservations ORDER BY request_id;""")


def run(db):
    def dump():
        return subprocess.check_output(db[:db.index("psql")] +
                                       ["pg_dump", "-U", "postgres", "shop"],
                                       text=True, timeout=20)

    def restore(name, archive):
        # Only fixed local fixture names and dumps from this same container.
        sql(db, f"CREATE DATABASE {name};")
        target = db + ["-d", name]
        sql(target, archive)
        return target

    sql(db, "CREATE DATABASE shop;")
    shop = db + ["-d", "shop"]
    sql(shop, (HERE / "setup.sql").read_text())
    initial = dump()
    left = restore("left_copy", initial)
    right = restore("right_copy", initial)

    # Both transactions can reserve the same unit before either commits.
    a = held(request(left, "A"), "left_agent", RESERVE)
    b = held(request(right, "B"), "right_agent", RESERVE)
    check(finish(a) == "A" and finish(b) == "B", "independent rehearsals failed")
    check(state(left) == "0\nA|WIDGET" and state(right) == "0\nB|WIDGET", "copies mixed")
    check(state(shop) == "1", "rehearsal changed the shop")
    print("Copies: A and B each reserved one. Shop still has one.")

    # The helper observes pg_blocking_pids before allowing A to commit.
    a = held(request(shop, "A"), "first_writer", RESERVE)
    b = waiting(request(shop, "B"), "second_writer", RESERVE, "first_writer")
    check(finish(a) == "A" and finish(b, "") == "", "expected one winning write")
    check(state(shop) == "0\nA|WIDGET", "incorrect shared reservation")
    accepted = dump()
    print("Shop: B waited for A. Only A reserved the last item.")

    # The operator knows the receipt was deleted by mistake, without releasing stock.
    sql(shop, """DELETE FROM reservations WHERE request_id='A';
                 UPDATE inventory SET available=2 WHERE sku='WIDGET';""")
    check(sql(request(shop, "C"), RESERVE) == "C", "later reservation failed")
    later = "1\nC|WIDGET"
    check(state(shop) == later, "unexpected state before repair")

    def receipt(copy):
        return sql(copy, "SELECT request_id,sku FROM reservations WHERE request_id='A';")

    stale = restore("too_early", initial)
    check(receipt(stale) == "", "earlier snapshot already contains A")
    recovery = restore("recovery", accepted)
    row = receipt(recovery)
    check(row == "A|WIDGET", "no matching confirmed receipt")
    check(state(shop) == later, "restore replaced the live shop")
    key, sku = row.split("|")
    sql(shop + ["-v", "key=" + key, "-v", "sku=" + sku],
        "INSERT INTO reservations VALUES (:'key', :'sku');")
    repaired = "1\nA|WIDGET\nC|WIDGET"
    check(state(shop) == repaired, "repair changed stock or a later reservation")

    # A lost reply prompts a retry after restocking. The unique error must also
    # roll back the decrement in the same statement.
    retry = subprocess.run(request(shop, "A"), input=RESERVE, text=True,
                           capture_output=True, timeout=20)
    check(retry.returncode != 0 and "23505" in retry.stderr, "expected duplicate request")
    check(receipt(shop) == row and state(shop) == repaired, "retry consumed another unit")
    check(state(recovery) == "0\nA|WIDGET", "repair changed the historical copy")
    print("Recovery: A restored, C kept. Retrying A left one unit available.")


if __name__ == "__main__":
    with postgres(image=PG19) as database:
        check(sql(database, "SHOW server_version_num;") == "190000", "expected Postgres 19.0")
        run(database)
