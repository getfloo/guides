"""Interrupt a local subprocess after it publishes one complete artifact."""
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
from tempfile import TemporaryDirectory


def publish(directory):
    artifact = b"item,score\nsynthetic,9\n"
    name = "part-0001.csv"
    manifest = {"file": name, "sha256": hashlib.sha256(artifact).hexdigest(), "rows": 1}
    for final, data in ((name, artifact), ("checkpoint.json", json.dumps(manifest).encode())):
        temp = directory / (final + ".part")
        with temp.open("wb") as fp:
            fp.write(data)
            fp.flush()
            os.fsync(fp.fileno())
        temp.replace(directory / final)
    (directory / "part-0002.csv.part").write_text("unfinished")
    print("checkpoint ready", flush=True)
    sys.stdin.readline()


if len(sys.argv) > 1:
    publish(Path(sys.argv[1]))
else:
    with TemporaryDirectory() as temp:
        path = Path(temp)
        with subprocess.Popen(
            [sys.executable, __file__, temp], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, text=True
        ) as child, selectors.DefaultSelector() as waiter:
            try:
                waiter.register(child.stdout, selectors.EVENT_READ)
                assert waiter.select(5), "producer did not publish within deadline"
                assert child.stdout.readline().strip() == "checkpoint ready"
                try:
                    child.wait(timeout=0.2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=2)
                else:
                    raise AssertionError("expected unfinished subprocess to time out")
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=2)
        checkpoint = json.loads((path / "checkpoint.json").read_text())
        data = (path / checkpoint["file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == checkpoint["sha256"]
        assert len(data.splitlines()) - 1 == checkpoint["rows"] == 1
        assert (path / "part-0002.csv.part").exists()
        assert not (path / "part-0002.csv").exists()
        print("Recovered one verified row after timeout; ignored the unfinished shard.")
