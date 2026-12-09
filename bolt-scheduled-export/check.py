"""Run an exported app's local synthetic report command from a cron-shaped manifest."""
import csv
from hashlib import sha256
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory
import tomllib

config = """
[cron.export-report]
schedule = "0 3 * * *"
command = "python3 export.py"
service = "web"
"""
job = tomllib.loads(config)["cron"]["export-report"]
with TemporaryDirectory() as scratch:
    path = Path(scratch)
    (path / "export.py").write_text(
        'from pathlib import Path\nPath("report.csv").write_text("sku,qty\\nexample,7\\n")\n')
    subprocess.run(shlex.split(job["command"]), cwd=path, check=True, timeout=5)
    artifact = (path / "report.csv").read_bytes()
    assert list(csv.DictReader(artifact.decode().splitlines())) == [{"sku": "example", "qty": "7"}]
    assert sha256(artifact).hexdigest() == sha256(b"sku,qty\nexample,7\n").hexdigest()
print("The mapped export command produced report.csv with 1 verified row.")
