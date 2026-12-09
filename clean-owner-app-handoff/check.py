"""Run a synthetic handed-off app using only the documented recipient environment."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

source = """import os
from pathlib import Path
role=os.environ['REPORT_OWNER']
dataset=Path(os.environ['REPORT_DATA'])
print(role, dataset.read_text().strip())
"""

with TemporaryDirectory() as temp:
    root=Path(temp)
    portable=root/"report.py"
    portable.write_text(source)
    data=root/"approved-report.txt"
    data.write_text("synthetic total=42")
    clean={"PATH":os.defpath,"REPORT_OWNER":"recipient-owned","REPORT_DATA":str(data)}
    result=subprocess.check_output([sys.executable,str(portable)],env=clean,
                                   cwd=root,text=True,timeout=5).strip()
    assert result == "recipient-owned synthetic total=42"
    missing=subprocess.run([sys.executable,str(portable)],env={"PATH":os.defpath},cwd=root,
                           capture_output=True,text=True,timeout=5)
    assert missing.returncode != 0 and "REPORT_OWNER" in missing.stderr
print("Handoff ran under recipient configuration only; missing dependency failed visibly.")
