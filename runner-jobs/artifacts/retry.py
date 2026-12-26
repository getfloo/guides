"""Check the recorded pytest build input, optionally against the original ZIP."""
import argparse
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

RUN = 51803666680
HEAD = "1fb1f5d97befb9d0250d72c104731d798fec8a8e"
MERGE = "f951e6e04bf76e85d35b97ed8bbf4664025b5f24"
ARTIFACT = 17855476735
SIZE = 2290902
DIGEST = "sha256:320a6685b177b0671eea867f966dd5569f9f9e54d075b882bf4f44bd698d41b4"
SOURCE = "pytest-10.0.0.dev313+gf951e6e04.tar.gz"
SOURCE_SHA = "ef432b390c961573004c455845060b0d77626da380cb06b31bac09a07288d6f6"


def snapshot():
    return json.loads(Path(__file__).with_name("retry.json").read_text())


def utc(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def check(data):
    artifact, merge = data["artifact"], data["merge"]
    if (merge["sha"] != MERGE or len(merge["parents"]) != 2
            or merge["parents"][1] != HEAD):
        raise ValueError("Wrong merge or PR head")
    if (artifact["id"] != ARTIFACT or artifact["name"] != "Packages"
            or artifact["digest"] != DIGEST or artifact["size_in_bytes"] != SIZE
            or artifact["workflow_run"] != {"id": RUN, "head_sha": HEAD}
            or artifact["expired"] is not False):
        raise ValueError("Expected the retained artifact from this run")
    if data["source_file"] != SOURCE or data["source_sha256"] != SOURCE_SHA:
        raise ValueError("Source package changed")

    build, failed, retry = data["jobs"]
    expected = [(160152634943, 1, "success"), (160152824494, 1, "failure"),
                (160162231733, 2, "success")]
    created, expires = utc(artifact["created_at"]), utc(artifact["expires_at"])
    previous_end = None
    for job, identity in zip((build, failed, retry), expected):
        if (job["id"], job["run_attempt"], job["conclusion"]) != identity:
            raise ValueError("Unexpected job, attempt or result")
        if (job["run_id"] != RUN or job["head_sha"] != HEAD or job["checkout"] != MERGE
                or job["artifact_id"] != ARTIFACT or job["digest"] != DIGEST
                or job["source"] != SOURCE):
            raise ValueError("Job input does not match the build")
        step = job["step"]
        name = "Build and Check Package" if job is build else "Download Package"
        if step["name"] != name or step["conclusion"] != "success":
            raise ValueError("Missing successful build or download")
        start, end = utc(job["started_at"]), utc(job["completed_at"])
        a, b = utc(step["started_at"]), utc(step["completed_at"])
        if not start <= a <= b <= end or (previous_end and start < previous_end):
            raise ValueError("Inconsistent job or step times")
        if job is build and not a <= created <= b:
            raise ValueError("Artifact created outside the package step")
        if job is not build and not created <= a <= b < expires:
            raise ValueError("Download outside the retention window")
        previous_end = end
    return int((utc(build["completed_at"]) - utc(build["started_at"])).total_seconds())


def check_zip(stream):
    # Read only this known archive. Check its bytes before opening any member.
    raw = stream.read(SIZE + 1)
    if len(raw) != SIZE or "sha256:" + sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Wrong ZIP size or digest")
    with ZipFile(BytesIO(raw)) as archive:
        if sha256(archive.read(SOURCE)).hexdigest() != SOURCE_SHA:
            raise ValueError("Wrong source package digest")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip-stdin", action="store_true", help="verify the original ZIP on stdin")
    args = parser.parse_args()
    try:
        seconds = check(snapshot())
        if args.zip_stdin:
            check_zip(sys.stdin.buffer)
            print("ZIP and source package digests verified")
    except (ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(f"Recorded package {ARTIFACT} matched both downloads at {MERGE[:8]}")
    print(f"Package job: {seconds}s, modeled repeat at 0.007 credits/min: "
          f"{seconds * 0.007 / 60:.6f} credits")


if __name__ == "__main__":
    main()
