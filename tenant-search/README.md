# Can another customer's records change my nearest neighbors?

Customer A has 1,000 records. Keep its 20 queries fixed while B grows to 100,000 records. Compare IDs before comparing elapsed time. A short result can look fast.

From the repository root use Python 3.10+ and Docker. Each run starts a disposable, network-isolated Postgres with pgvector. The first run can pull the pinned image. Give each run a new output directory outside the checkout.

```bash
python3 -B tenant-search/replay.py ../recall-small --through 10000
```

For all 32 cells, including the last 90,000 inserts in each distribution, run

```bash
python3 -B tenant-search/replay.py ../recall-full
```

## What changes

A has 20 clusters spaced 2,000 units apart. The 50 points in each cluster have L2 distances 20 through 69 from that query. The script derives the ten expected IDs independently and checks every exact query. B's deterministic points span the same clusters. The far control shifts only their second coordinate by 3,000. Both distributions add B rows to totals of 0, 1,000, 10,000 and 100,000. Four dimensions and engineered overlap make this a stress case. Substitute representative embeddings before choosing an index.

| Arm | Index and work |
| --- | --- |
| exact_rows | B-tree on tenant, sort the 1,000 eligible distances |
| shared | One HNSW graph, insert the next group into the existing index |
| rebuilt | Load the same rows without the index, rebuild the full shared graph at every stage |
| isolated | Retain a separate A-only table and graph. Its costs exclude B's storage and writes |

HNSW uses m=16, ef_construction=64, ef_search=40 and iterative scans off. The comparison holds the search budget fixed. [Iterative scans](https://github.com/pgvector/pgvector#iterative-index-scans) are a separate tuning option. The experiment discourages sequential scans to exercise the chosen indexes and disables parallelism. Inspect your own planner choices before changing them.

## Read the evidence

The reader is a non-owner role with SELECT and an A-only row policy. For every cell, the owner checks B's row count. Before scoring, the reader counts all visible IDs without a tenant filter and explicitly requests B. The replay fails on any forbidden row or missing A row, independent of recall. Access checks run in a disposable database with synthetic roles.

Each JSON file holds 20 warm-up EXPLAIN ANALYZE plans with buffers and 200 samples as [query number, IDs, milliseconds]. Inspect the index name and rows removed by the filter. Each query runs ten times with rotating starting positions. The CSV reports exact ID hits divided by 2,000 and the number of calls returning fewer than ten IDs. The nearest-rank p95 is the 190th of 200 sorted database-side times including dynamic planning and array collection. These are warm repeated statements, not 200 independent users.

The [example CSV](sample.csv) is one local Linux arm64 run with Postgres 17.11 and pgvector 0.8.6. Read index_bytes as the size of that index alone. insert_ms includes generating and inserting the new rows with any existing index. build_ms times CREATE INDEX, excluding the drop. Both include local psql overhead. A dash means no such operation. HNSW builds, cache state and host load vary. No hosted latency, capacity, quality guarantee or provider bill follows from this run.

If every result matters and the eligible set is small, start with the exact query. For larger sets, test [separate tables or list partitions](https://github.com/pgvector/pgvector#multitenancy) against the same exact IDs. Keep authorization in place on every readable path.

## What did the local trial find?

With 10,000 nearby B rows, the shared graph recovered 1,370 of 2,000 expected IDs. Every call returned six or seven IDs. Query 0's plan used shared_idx, removed 34 candidates and returned six. The separate graph and the exact sort each recovered all 2,000. At 100,000 nearby rows the shared graph returned zero IDs. Rebuilding it still returned zero.

Even with the distant B rows, the shared graph missed entire query clusters. At 100,000 distant rows it recovered 900 IDs and the rebuild recovered 800. Rebuilding changes the graph. Recheck your own overlap, index and search budget.

The 10,000-near shared index occupied 3,506,176 bytes after adding 9,000 rows in 5.17 seconds. The rebuild loaded those rows in 32 ms and built its index in 852 ms. The offline rebuild drops its old index first. It does not preserve online availability. Host load and disk pressure varied during this run. Use the timings to check the method, not to size a service.

In a second run through 10,000 B rows, both nearby shared arms again recovered 1,370 IDs. With distant records the incremental index recovered 1,500 and the rebuild recovered 1,800, compared with 1,700 each in the first run. Keep the data fixed and repeat graph construction before treating a difference as stable.
