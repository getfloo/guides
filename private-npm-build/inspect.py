"""Search final image config and materialized layers for the fake access token."""
import io
import json
from pathlib import Path
import sys
import tarfile

image, config = sys.argv[1:]
needle = Path(config).read_text().strip().rsplit("=", 1)[1].encode()


def assert_absent(stream):
    tail = b""
    for data in iter(lambda: stream.read(1024 * 1024), b""):
        joined = tail + data
        assert needle not in joined, "synthetic token found in final image bytes"
        tail = joined[-len(needle) + 1:]


with tarfile.open(image, "r") as archive:
    manifest = json.load(archive.extractfile("manifest.json"))
    assert manifest
    for item in manifest:
        assert_absent(archive.extractfile(item["Config"]))
        for layer in item["Layers"]:
            with tarfile.open(fileobj=archive.extractfile(layer), mode="r|*") as contents:
                for entry in contents:
                    if entry.isfile():
                        assert_absent(contents.extractfile(entry))
print("Final image configuration and layer files contain no synthetic registry token.")
