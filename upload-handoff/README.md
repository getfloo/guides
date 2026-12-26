# Can a worker miss the upload notification?

From the repository root with Python 3.11+ and Docker running, run
`python3 -B upload-handoff/check.py`. The first run may download the pinned
Postgres 17 Alpine image. The disposable database has no published port,
uses an isolated network namespace and is removed at exit.

Five checks cover two separate boundaries.

* Count missing part lengths for 2 GB and 2 GiB without allocating the files.
  A final part short by one byte still needs replacement.
* Reassemble 17 bytes from three synthetic parts, then lose the completion
  reply. Rechecking the same version twice queues one conversion.
* Refuse a truncated file, a same-length change and a stale version.
* Publish with the listener offline. A new direct Postgres session commits
  `LISTEN`, then scans the job table and finds `7|2` without a notification.
* With a listener connected, roll back the transaction, then commit and
  retry. Only the first commit sends a wake-up.

The test simulates object storage with local bytes. It exercises real
Postgres transactions and notifications. It does not perform an S3 transfer
or measure hosted performance. The queue is a single synthetic upload
with metadata already present. Scope real uploads to authorized projects,
use an immutable object version and verify against a trusted checksum.
A queued row still needs a claim and a retry-safe consumer.

See [Floo multipart uploads](https://getfloo.com/docs/guides/cloud-storage#how-do-i-resume-a-2-gb-upload)
and [publication](https://getfloo.com/docs/guides/publish-a-completed-upload-once).
