# Can a replacement instance read the same search index?

Run `python3 -B search-index-recovery/check.py` from the repository root
with Python 3.11+ and Docker on macOS or Linux. The pinned Python image
may be downloaded once. Every container runs with networking disabled.

Two tests build a tiny SQLite full-text index. Each operation runs in a new
container. Expect the following results.

| Replacement | Lookup for copper |
| --- | --- |
| Empty scratch directory | unavailable |
| Same Docker volume reattached | SKU-42 |
| Fresh directory with a verified snapshot | SKU-42 |
| Truncated or same-size damaged snapshot | rejected before publication |

The volume is temporary and removed after each test. The parent holds a
copy of the closed database and its expected SHA-256 digest. Standard input
stands in for a versioned object download. A replacement checks the digest
and a known query before renaming the file into place.

The fixture uses no hosted mount, storage API or live writers. For a running
index use the engine's snapshot procedure. Keep the approved digest and
object version in a trusted record. See the [Floo Storage decision](https://getfloo.com/docs/guides/cloud-storage#will-my-search-index-survive-a-container-replacement).
