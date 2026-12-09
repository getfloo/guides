"""Collect identically named artifacts from two synthetic workers."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory


def write_artifact(root, worker, body):
    relative = Path(worker) / "result.csv"
    target = root / relative
    target.parent.mkdir()
    target.write_text(body)
    return {"worker": worker, "path": relative.as_posix(),
            "sha256": sha256(target.read_bytes()).hexdigest()}


with TemporaryDirectory() as directory:
    root = Path(directory)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(write_artifact, root, worker, f"result\n{score}\n")
                   for worker, score in (("task-a", 2), ("task-b", 9))]
        index = sorted((f.result() for f in futures), key=lambda item: item["worker"])
    (root / "manifest.json").write_text(json.dumps(index))
    stored = json.loads((root / "manifest.json").read_text())
    assert [item["path"] for item in stored] == ["task-a/result.csv", "task-b/result.csv"]
    data = [(root / entry["path"]).read_bytes() for entry in stored]
    assert data == [b"result\n2\n", b"result\n9\n"]
    assert [sha256(body).hexdigest() for body in data] == [entry["sha256"] for entry in stored]
    print("Collected two result.csv files in distinct namespaces; both checksums matched.")
