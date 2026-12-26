"""Exercise database grants and stale memberships on three disposable databases."""
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "field-checks"))
from db import check, sql

PG19 = "postgres@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8"
READ = "SELECT available FROM inventory WHERE sku='WIDGET'"
SITES = {"shop": 6, "review": 7, "sibling": 8}


@contextmanager
def postgres():
    container = subprocess.check_output(
        ["docker", "run", "-d", "--rm", "--network", "none",
         "-e", "POSTGRES_PASSWORD", "-e", "POSTGRES_HOST_AUTH_METHOD=scram-sha-256", PG19],
        env=dict(os.environ, POSTGRES_PASSWORD=secrets.token_hex(20)), text=True).strip()
    try:
        for _ in range(60):
            if subprocess.run(["docker", "exec", container, "pg_isready", "-q",
                               "-h", "127.0.0.1", "-U", "postgres"]).returncode == 0:
                break
            time.sleep(0.5)
        else:
            raise RuntimeError("local server not ready")
        yield ["docker", "exec", "-i", container, "psql", "-XqAt", "-U", "postgres",
               "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose"]
    finally:
        subprocess.run(["docker", "rm", "-fv", container], stdout=subprocess.DEVNULL, check=True)


def run(db, cli):
    check(sql(db, "SHOW server_version_num") == "190000", "expected Postgres 19.0")
    sql(db, "CREATE DATABASE shop;")
    source = db + ["-d", "shop"]
    sql(source, """
        CREATE TABLE stock(customer int, sku text, available int,
                           PRIMARY KEY(customer,sku));
        INSERT INTO stock VALUES (1,'WIDGET',6),(2,'WIDGET',90);
        CREATE TABLE members(person text, customer int, PRIMARY KEY(person,customer));
        INSERT INTO members VALUES ('kim',1),('lee',2);
        CREATE VIEW inventory AS
          SELECT s.sku,s.available FROM stock s JOIN members m USING(customer)
          WHERE m.person='kim';
    """)
    # The view models Kim's fixed report. Each database gets its own login.
    passwords = {site: secrets.token_hex(20) for site in SITES}
    for site, quantity in SITES.items():
        if site != "shop":
            sql(db, f"CREATE DATABASE {site} TEMPLATE shop;")
        role = site + "_reader"
        sql(db, f"""CREATE ROLE {role} LOGIN PASSWORD '{passwords[site]}';
                    REVOKE CONNECT ON DATABASE {site} FROM PUBLIC;
                    GRANT CONNECT ON DATABASE {site} TO {role};""")
        sql(db + ["-d", site], f"""UPDATE stock SET available={quantity} WHERE customer=1;
                                  GRANT SELECT ON inventory TO {role};""")

    def query(login, target, statement=READ):
        cmd = db[:3] + ["-e", "PGPASSWORD"] + db[3:]
        cmd[cmd.index("-U") + 1] = login + "_reader"
        result = subprocess.run(cmd + ["-h", "127.0.0.1", "-w", "-d", target],
                                input=statement, text=True, capture_output=True,
                                env=dict(os.environ, PGPASSWORD=passwords[login]), timeout=15)
        return result.returncode, result.stdout.strip(), result.stderr

    def read(site):
        code, rows, _ = query(site, site)
        check(code == 0, "local read failed")
        return rows

    for site, quantity in SITES.items():
        check(read(site) == str(quantity), "wrong customer or database")
        for target in SITES.keys() - {site}:
            code, _, err = query(site, target)
            check(code != 0 and "permission denied for database" in err, "wrong CONNECT grant")
        for statement in ["SELECT * FROM stock", "UPDATE stock SET available=0 WHERE false"]:
            code, _, err = query(site, site, statement)
            check(code != 0 and "42501" in err, "unexpected table access")
    print("WIDGET: shop 6, review 7, sibling 8. Six cross-database connections denied.")

    if cli:
        from query_target import check_targets
        check_targets(READ, read)

    sql(source, "DELETE FROM members WHERE person='kim';")
    check(read("shop") == "", "shop retained access")
    check(read("review") == "7" and read("sibling") == "8", "expected copied memberships")
    for site in ("review", "sibling"):
        sql(db + ["-d", site], "DELETE FROM members WHERE person='kim';")
        check(read(site) == "", "removed member still sees a row")
        if site == "review":
            check(read("sibling") == "8", "change leaked to sibling")
        check(sql(db + ["-d", site], "SELECT available FROM stock WHERE customer=2;") == "90",
              "other customer changed")
    print("Removing Kim in the shop left both copies readable. Removing Kim there hid both rows.")


if __name__ == "__main__":
    with postgres() as database:
        run(database, "--cli" in sys.argv)
