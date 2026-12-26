# How long did the first job wait, and what did the retry cost?

Run from the repository root with Python 3.10 or later.

```bash
python3 -B runner-jobs/attempts/trace.py
python3 -B runner-jobs/attempts/test_trace.py
```

The local example pairs ten single-job workflow runs per runner by revision and outcome. The test fails once on run 8 on both runners, then passes on the same commit. This is a 10% run retry rate. Each side has eleven attempts and ten passing runs.

| Synthetic runner | Ten passing attempts | Failed attempt | Total | Cost per passing run |
| --- | ---: | ---: | ---: | ---: |
| A | $0.60 | $0.30 | $0.90 | $0.090 |
| B | $0.80 | $0.08 | $0.88 | $0.088 |

A runs each passing job in 60 seconds. Its one failure takes 300 seconds. B takes 80 seconds each time. The fixture uses an invented $0.001 per running second on both sides. Ignoring the failed attempt reverses the choice.

## Read a real job without scheduling one

The following optional read uses the GitHub CLI with Actions read access to an [existing public run](https://github.com/getfloo/guides/actions/runs/51822888419). It needs no Floo credentials. Use a scratch directory for exports and keep private repository data out of source control.

```bash
jobs=$(mktemp) &&
gh api --paginate --slurp 'repos/getfloo/guides/actions/runs/51822888419/jobs?filter=all&per_page=100' > "$jobs" &&
python3 -B runner-jobs/attempts/trace.py "$jobs" --job replay --step 'Run bash frontend-env-var/check.sh'
```

The selected step is one of several checks. Time after it includes other checks. GitHub can remove older run records. For your own runs, substitute one repository and run ID per file, then supply the files together with the exact job and step names. [List jobs with filter=all](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run) to retain retries. The default returns the latest execution.

- Pre-start time runs from job creation to job start. It can include image preparation, scheduling and capacity waits. A single trace cannot separate them.
- Before-test time runs from job start to the chosen step. Test time ends when that step finishes. After-test time ends at job completion.
- Use a fixed commit, runner size, test selection, toolchain and dependency cache state for the first job after a runner update and a repeat. A first observation alone does not establish an image miss. Record independent image evidence or mark the state unknown.

## Add settled charges

Use one set of exports per runner. Add `--costs costs.json` with one settled USD charge per job ID, for example `{"11":"0.30","12":"0.06"}`. Use actual IDs and charges. No cost is inferred from time. A missing cost stops the calculation. For Floo, match [recent jobs](https://getfloo.com/docs/cli/runners#what-did-each-repository-spend) by job ID before the 50-job window moves.

The report covers one named check repeated on every attempt. Use a single-job workflow for whole-run costs. It rejects gaps in observed attempts, ambiguous names, cancelled tests and test results that disagree with the job. Account for excluded work separately. It cannot detect a missing final attempt or an omitted run from an incomplete export. Confirm the final attempt number in GitHub and match test identities, failure causes and retry policy across providers before drawing a conclusion.

## How long did the retry take to pass?

Measure from creation of the first job to completion of the first passing job. Separate the gap between jobs from the time each job waits to start. A gap can include time spent waiting for a person to request a rerun or for a dependency to finish.

```bash
python3 -B runner-jobs/attempts/retry_delay.py
python3 -B runner-jobs/attempts/test_retry_delay.py
```

Both synthetic jobs fail once and pass once on the same commit. Each attempt waits five seconds to start and spends five seconds on setup and cleanup combined.

| Case | Test per attempt | Gap before the next job exists | Time to first pass |
| --- | ---: | ---: | ---: |
| A | 20 s | 240 s | 300 s |
| B | 40 s | 15 s | 115 s |
| A with B’s gap | 20 s | 15 s | 75 s |

A’s tests finish faster. B gets a result sooner until both use the same retry gap. Compare retry policies before buying faster runners.

For a local export, run the [read-only example above](#read-a-real-job-without-scheduling-one) in the same shell. Check the last attempt number in GitHub and supply it separately. The example assumes one attempt.

```bash
python3 -B runner-jobs/attempts/retry_delay.py "$jobs" --job replay --step 'Run bash frontend-env-var/check.sh' --final-attempt 1
```

Select one identically named job and step that ran on every attempt. The report stops timing at the first pass. If every attempt failed, it reports the observed phases and a null time to pass. Cancelled or missing attempts and overlapping intervals before the first pass require separate investigation. This measures one check. It cannot attribute a delay to image initialization or measure the time until every required check passes.
