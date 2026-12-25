"""Inspect the linux/amd64 application manifest of a local Buildx export."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile


def inspect_image(path, expected):
    with tarfile.open(path) as archive:
        def blob(desc):
            kind, digest = desc["digest"].split(":")
            data = archive.extractfile(f"blobs/{kind}/{digest}").read()
            if kind != "sha256" or hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("artifact digest mismatch")
            return data

        index = json.load(archive.extractfile("index.json"))
        candidates = []
        pending = list(index["manifests"])
        while pending:
            desc = pending.pop()
            item = json.loads(blob(desc))
            if "manifests" in item:
                pending.extend(item["manifests"])
            elif desc.get("platform", {}).get("architecture") == "amd64":
                if desc["platform"]["os"] == "linux":
                    candidates.append((desc, item))
        (descriptor, image), = candidates
        config = json.loads(blob(image["config"]))
        if (config["os"], config["architecture"]) != ("linux", "amd64"):
            raise ValueError("wrong platform")
        layer, = image["layers"]
        with tarfile.open(fileobj=io.BytesIO(blob(layer))) as payload:
            if payload.extractfile("report.txt").read() != expected:
                raise ValueError("wrong report")
        return descriptor["digest"]


def build(root, label, content):
    context = root / ("changed-inputs" if label == "changed" else "inputs")
    context.mkdir(exist_ok=True)
    (context / "Dockerfile").write_text(
        "FROM scratch AS inputs\nCOPY report.txt /build/report.txt\n"
        "FROM scratch\nCOPY --from=inputs /build/report.txt /report.txt\n")
    report = context / "report.txt"
    if not report.exists():
        report.write_bytes(content)
    tar = root / f"{label}.tar"
    subprocess.run(["docker", "buildx", "build", "--network=none", "--platform=linux/amd64",
                    "--build-arg", "SOURCE_DATE_EPOCH=0", "--output", f"type=oci,dest={tar}",
                    str(context)], check=True, timeout=120)
    digest = inspect_image(tar, content)
    print(label, digest)
    return digest


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        a = build(root, "first", b"orders=17\n")
        b = build(root, "repeat", b"orders=17\n")
        c = build(root, "changed", b"orders=18\n")
        if a != b or a == c:
            raise SystemExit("expected two matching manifests then one new digest")
