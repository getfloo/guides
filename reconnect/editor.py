"""Run the local Yjs replay against a disposable Postgres."""
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "field-checks"))
from db import postgres

if __name__ == "__main__":
    with postgres() as db:
        subprocess.run(["node", str(Path(__file__).with_suffix(".cjs")), *db],
                       check=True, timeout=100)
