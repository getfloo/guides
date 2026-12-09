import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMMAND = [sys.executable, str(ROOT / "report.py")]


def run(*args):
    return subprocess.run([*COMMAND, *args], capture_output=True, text=True, check=False)


good = run()
assert good.returncode == 0, good
assert "PAY-01,ORDER-01,7180\n" in good.stdout
assert "PAY-01,ORDER-02,4825\n" in good.stdout
assert "PAY-02,ORDER-02,-1000\n" in good.stdout  # refund is in the later payout
assert "PAY-01,12005,12005,0\n" in good.stdout
assert "PAY-02,3350,3350,0\n" in good.stdout
print("PASS: both payouts match, including a refund settled in a later payout")

with tempfile.TemporaryDirectory() as folder:
    deposits = Path(folder) / "deposits.csv"
    deposits.write_text("payout_id,cents\nPAY-01,12004\nPAY-03,700\n")
    mismatch = run("--deposits", str(deposits))
    assert mismatch.returncode == 1, mismatch
    assert "PAY-01,12005,12004,1\n" in mismatch.stdout
    assert "PAY-02,3350,MISSING,MISSING\n" in mismatch.stdout
    assert "PAY-03,MISSING,700,MISSING\n" in mismatch.stdout
    print("PASS: one-cent difference and unmatched payouts are visible")

    tx = Path(folder) / "transactions.csv"
    lines = (ROOT / "fixtures" / "transactions.csv").read_text().splitlines()
    tx.write_text("\n".join([*lines, lines[1]]) + "\n")
    duplicate = run("--transactions", str(tx))
    assert duplicate.returncode == 2, duplicate
    assert "duplicate transaction ID: T-001" in duplicate.stderr
    print("PASS: duplicate transactions fail rather than inflating the report")
