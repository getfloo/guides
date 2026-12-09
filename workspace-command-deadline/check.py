"""Verify a command deadline alone does not imply workspace data disappeared."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


with TemporaryDirectory() as temp:
    state=Path(temp,"checkpoint.txt")
    state.write_text("saved")
    try:
        subprocess.run([sys.executable,"-c","import time;time.sleep(10)"],
                       cwd=temp,timeout=.3,check=True)
    except subprocess.TimeoutExpired:
        pass
    else:
        raise AssertionError("slow command did not time out")
    result=subprocess.check_output([sys.executable,"-c",
        "from pathlib import Path;print(Path('checkpoint.txt').read_text())"],
        cwd=temp,text=True,timeout=3)
    assert result.strip() == "saved"
assert not state.exists()
print("One command timed out; the next read the checkpoint; workspace cleanup was separate.")
