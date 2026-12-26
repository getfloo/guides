"""Search final image config and materialized layers for the fake access token."""
import json
from pathlib import Path
import sys
import tarfile

image, config, log = sys.argv[1:]
needle = Path(config).read_text().strip().rsplit("=", 1)[1].encode()


def assert_absent(stream):
    tail = b""
    for data in iter(lambda: stream.read(1024 * 1024), b""):
        joined = tail + data
        if needle in joined:
            raise ValueError("synthetic token found in build evidence")
        tail = joined[-len(needle) + 1:]


with open(log, "rb") as output:
    assert_absent(output)
with tarfile.open(image, "r") as archive:
    manifest = json.load(archive.extractfile("manifest.json"))
    if not manifest:
        raise ValueError("empty image manifest")
    for item in manifest:
        assert_absent(archive.extractfile(item["Config"]))
        for layer in item["Layers"]:
            with tarfile.open(fileobj=archive.extractfile(layer), mode="r|*") as contents:
                for entry in contents:
                    if entry.isfile():
                        assert_absent(contents.extractfile(entry))
print("Build log, final image configuration and layer files contain no synthetic registry token.")
