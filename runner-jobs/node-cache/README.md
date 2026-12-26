# Can better cache reuse beat faster jobs?

Run this from the repository root with Python 3.10 or later. The local comparison reads a CSV. The tests exercise the restore classifier with synthetic action outputs. Neither command starts a workflow or installs packages.

```bash
python3 -B runner-jobs/node-cache/compare.py
python3 -B runner-jobs/node-cache/test_compare.py
```

| Invented runner | Exact hits | Mean run on hit | Mean run on miss | Queue plus run, mean | Total / passes |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 1/5 | 20 s | 100 s | 92 s | $0.42 / 4 = $0.105 |
| B | 4/5 | 40 s | 120 s | 59 s | $0.28 / 4 = $0.070 |

A finishes sooner for either cache state. B has more hits, so it costs less per passing job in this sample. Each runner paid for one failure. These are synthetic charges, independent of any provider's prices.

## Would the cheaper runner change at the same cache hit rate?

Yes in this sample. B had four exact hits and A had one. Give each runner the same mix of restores to see how much the choice depends on those hits.

```bash
python3 -B runner-jobs/node-cache/same_mix.py --exact 50
python3 -B runner-jobs/node-cache/same_mix.py --exact 0
python3 -B runner-jobs/node-cache/test_same_mix.py
```

| Attempt mix | A per pass | B per pass |
| --- | ---: | ---: |
| Original sample | $0.1050 | $0.0700 |
| Half exact hits and half misses on both | $0.0686 | $0.0914 |
| All misses on both | $0.1333 | $0.1200 |

The 50% scenario puts A at 60 seconds per attempt and B at 80, excluding queue time. With the queue included, the means are 68.375 and 83 seconds. Both have a modeled pass rate of 87.5%. On A, half of $0.02 plus half of $0.10 gives $0.06 per attempt. Divide by 0.875 for the cost per pass.

For a private CSV in the [sample format](sample.csv), run `python3 -B runner-jobs/node-cache/same_mix.py attempts.csv --exact 60 --partial 10`. That assigns 30% to misses. Use integer percentages. Enter the partial share explicitly if your file contains any [partial matches](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching#cache-key-matching).

- Keep each failure and cancellation with its charge. Weight mean charge and pass rate separately within each restore state. Averaging the costs per pass would drop charges from a state with no passes.
- The script rejects unpaired attempts, unknown restore outcomes and a requested state missing on either runner. A zero modeled pass rate yields `null`. If restore was disabled, keep that workload separate.
- Compare the same code, tools and tests. Use settled charges on the same basis. The calculation excludes plan fees and unused allowances unless you put them in the input. Keep the original totals for your bill.

A's exact-hit result and B's miss result each come from one job. This scenario holds within-state behavior fixed. It cannot tell you whether a runner can achieve the new hit rate or whether the cache caused the difference.

## Collect comparable attempts

1. Use [compare.yml](compare.yml) only on a trusted private repository with public npm dependencies, a root `package-lock.json`, an exact Node version in `.nvmrc` and a read-only `npm test`. [Connect one repository](https://getfloo.com/docs/cli/runners) and confirm the Floo label is available. Keep required checks in place.
2. Save the file as `.github/workflows/npm-comparison.yml` on the default branch. Each manual dispatch on that branch starts two potentially billable jobs. Check the SHA, Node and npm versions, lockfile digest and test selection on both sides before using the results.
3. [setup-node](https://github.com/actions/setup-node/blob/8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce/src/cache-restore.ts#L30-L74) restores npm's package cache. Keep `npm ci` on hits. The workflow reports `exact` when both nonempty keys match, `partial` on another restored key, `miss` on a confirmed miss and `unknown` for missing or inconsistent output. Inspect the post-job save on a miss. Repeat on the same revision and record what restored. A second run can miss too.
4. Copy [sample.csv](sample.csv) and replace every row. Give the two attempts from each dispatch or rerun the same unique pair ID. Include failures and cancellations. Use `unknown` when setup never ran. Record seconds from queue to start and from start to end. Only enter zero for a verified zero. Wait for settled charges in USD, using the same allowance and overhead policy on both sides. Keep unresolved rows for investigation before comparing.
5. Run `python3 -B runner-jobs/node-cache/compare.py attempts.csv`. Compare within each restore state and over the expected mix. Exact hit rate excludes unknowns. The overall cost per pass includes all charged attempts. A group without passes returns null. Check the [runner jobs window](https://getfloo.com/docs/cli/runners#what-did-each-repository-spend) before reconciling costs.

Remove the temporary workflow. If you moved a required check, restore its original runner label on a new commit and verify the new run. To check syntax locally with actionlint, run `actionlint -config-file runner-jobs/node-cache/actionlint.yaml runner-jobs/node-cache/compare.yml`.

## Can a fresh pnpm workspace build with only the saved store?

Use Node 26.15.0, pnpm 11.19.0 and Python 3.10 or later. Run from the repository root.

```bash
python3 -B runner-jobs/node-cache/pnpm_store.py
```

The [workspace](pnpm) has two packages. The report imports the billing function through a workspace link. The clock package uses `ms@2.1.3` from the npm registry. The cold install downloads that dependency. Installs use a frozen lockfile and disable lifecycle scripts.

1. An empty store fails [offline](https://pnpm.io/cli/install).
2. Install into a fresh store and build the report. Copy only the store into another clean checkout. Install offline and build again. Both reports must print minutes `[1,2,1]` and a total of 4.
3. Change the dependency version in one package without updating the lock. The frozen install must reject that checkout even with the store available.

The clock covers the install command only. It excludes copying the store and running the report. This local test cannot establish hosted cache hit rate or job speed.

For a real PR, make the same pnpm version available before the [setup-node cache step](https://github.com/actions/setup-node#caching-global-packages-data). Use `cache: pnpm` with `cache-dependency-path: pnpm-lock.yaml` for a shared root lock. Point to the actual file if nested. Run `pnpm install --frozen-lockfile` on every attempt. Compare the same commit, lock digest and report on each runner. Track exact restores and misses separately using the [matched attempt procedure](#collect-comparable-attempts).

## Did a cache miss mean the job lacked read access?

A green job can skip both cache actions. Run the synthetic acceptance checks with Python 3.10 or later from the repository root.

```bash
python3 -B runner-jobs/node-cache/modes.py
```

The two tests cover the [four explicit GitHub modes](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching#controlling-cache-access-with-cache-mode) and six negative cases. They check a model only. They do not inspect tokens or call a cache service.

| Effective cache-mode | Known seed | Save a new key | Later reader finds new key |
|---|---|---|---|
| read | hit | skipped | no |
| none | skipped | skipped | no |
| write | hit | saved | yes |
| write-only | skipped | saved | yes |

### Held acceptance trial for a trusted private workflow

Leave this trial off until you approve the job costs. Use one reviewed default branch, a manual trigger and the same runner label, ref and action versions throughout. Keep credentials and build inputs out of the fixture. Never grant writes to untrusted code.

1. Seed one harmless text marker using a trusted writer. Use a fresh key prefix for this trial. Confirm an exact hit from a separate reader with the same path.
2. For each explicit job mode, use separate restore and save steps. Restore that seed by exact key with no fallback. Then try to save a different marker under a new key unique to the mode. Run the same frozen install and tests even when restore is skipped.
3. In a later read job, check each new key and its contents. Recheck the seed. If the control misses or the cache backend changed, discard the trial. A miss alone cannot establish denial.
4. Compare action logs and the later reads with the table. Record a skipped action separately from a permitted miss. A shell step cannot read the action-only `ACTIONS_CACHE_MODE` variable. Never print the job token.

Keep the existing read-only defaults on untrusted triggers. For a reusable workflow, set the limit on the calling job. Confirm the [Floo cache path](https://getfloo.com/docs/cli/runners#can-pr-checks-and-releases-use-separate-runners) and any fallback before reporting a result.
