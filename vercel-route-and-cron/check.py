"""Map a synthetic Vercel route and nightly task to independently runnable entry points."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib

source = '{"crons":[{"path":"/api/nightly","schedule":"30 2 * * *"}]}'
destination = """
[cron.nightly]
schedule = "30 2 * * *"
command = "python3 sync.py"
service = "api"
"""
old = json.loads(source)["crons"][0]
new = tomllib.loads(destination)["cron"]["nightly"]
assert new["schedule"] == old["schedule"]
with TemporaryDirectory() as temp:
    root = Path(temp)
    (root / "sync.py").write_text("import json\nfrom pathlib import Path\nPath('state.json').write_text(json.dumps(dict(active=7)))\n")
    (root / "route.py").write_text("from pathlib import Path\nprint(Path('state.json').read_text())\n")
    subprocess.run([sys.executable, "sync.py"], cwd=root, check=True, timeout=5)
    assert json.loads(subprocess.check_output([sys.executable, "route.py"], cwd=root,
                                             text=True, timeout=5)) == {"active": 7}
print("Nightly schedule preserved and the route sees the synthetic refresh output.")
