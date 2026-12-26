# Can a release job have more access than a test on the same runner label?

Yes. On December 25, three jobs in `getfloo/floo-cli` requested `floo-2vcpu-4gib-ubuntu-2404` at commit `e2416d86b427f6eeb7d03030453340642975f8b3`. Each job ran separately. The label selects the runner size. [Workflow and job permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idpermissions) request access for the job.

| Public job | Requested access | Source |
| --- | --- | --- |
| [PR summary on a push](https://github.com/getfloo/floo-cli/actions/runs/51695778182/job/159806251621) | Read contents | [CI](https://github.com/getfloo/floo-cli/blob/e2416d86b427f6eeb7d03030453340642975f8b3/.github/workflows/ci.yml#L21-L22) |
| [Create the tag and start the release](https://github.com/getfloo/floo-cli/actions/runs/51726974201/job/159906806467) | Write contents and Actions | [Tag workflow](https://github.com/getfloo/floo-cli/blob/e2416d86b427f6eeb7d03030453340642975f8b3/.github/workflows/cut-release.yml#L40-L56) |
| [Publish from a tag](https://github.com/getfloo/floo-cli/actions/runs/51727004475/job/159908759161) | Write contents and attestations, request an identity token | [Release environment](https://github.com/getfloo/floo-cli/blob/e2416d86b427f6eeb7d03030453340642975f8b3/.github/workflows/release.yml#L118-L133) |

The [Floo Runners installation](https://getfloo.com/docs/cli/runners#connect-a-github-account) selects repositories for runner access. The repository's [workflow token](https://docs.github.com/en/actions/concepts/security/github_token) is separate. Check the effective permissions in each job log and review environment restrictions before moving release work.

## Does the checkout cleanup step prove Git saved a token?

No. The [four-vCPU test](https://github.com/getfloo/floo-cli/actions/runs/51695778182/job/159804962225) and the tag job both report `Post Run actions/checkout`. The [test](https://github.com/getfloo/floo-cli/blob/e2416d86b427f6eeb7d03030453340642975f8b3/.github/workflows/ci.yml#L32-L39) uses checkout v5.1.0’s [default of true](https://github.com/actions/checkout/blob/fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09/action.yml#L52-L54). The tag job sets `persist-credentials: false`. That option controls checkout’s Git configuration. It leaves the job’s requested write permissions intact.

If a second private checkout fails, check access to the [specific dependency repository](https://github.com/actions/checkout/blob/fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09/README.md#L273-L286). A job’s default token covers its own repository. Keep the second checkout in a trusted job with separately approved read access. Avoid adding write access to fix a read failure.

## Replay the four jobs

Run from the example repository with Python 3.10+.

```bash
python3 -B runner-jobs/access/roles.py
python3 -B runner-jobs/access/test_roles.py
```

[dec25.json](dec25.json) contains the selected job fields and direct checkout steps. `persist` is the declared setting, its pinned default or `none` for no direct checkout. `post` means the selected job recorded checkout cleanup. The replay checks job IDs, revision, labels, attempts and successful checkout steps. It cannot establish effective access, credential contents or environment approval.

To verify the declarations independently, use a local copy of the [pinned workflow directory](https://github.com/getfloo/floo-cli/tree/e2416d86b427f6eeb7d03030453340642975f8b3/.github/workflows) and Python with PyYAML available. Set `WORKFLOWS` to that directory. The script checks the byte digests of `ci.yml`, `cut-release.yml` and `release.yml` before reading selected YAML fields. It never runs a workflow.

```bash
python3 -B runner-jobs/access/roles.py --workflows "${WORKFLOWS:?}"
```

## Can I move Python package builds and keep releases on GitHub?

Change the build selector by event and keep the publish job on `ubuntu-latest`. In [this workflow](https://github.com/getfloo/floo-cli/blob/21619720af737fec0321ad334a7096c273bd46dd/.github/workflows/langchain-floo.yml#L18-L58), both jobs use the same `CI_ON_GITHUB` switch. The comment mentions tags, but neither selector checks the event. The tag condition controls whether publication runs.

### What the jobs prove

Two workflows ran on each PR head. All four builds uploaded `python-dist` on `floo-2vcpu-4gib-ubuntu-2404`. All four publish jobs were skipped.

| Head | Sandbox package | Hosting package |
| --- | ---: | ---: |
| `71892323` | [14 s](https://github.com/getfloo/floo-cli/actions/runs/49073090061/job/150950913461) | [15 s](https://github.com/getfloo/floo-cli/actions/runs/49073090050/job/150950913453) |
| `21619720` | [15 s](https://github.com/getfloo/floo-cli/actions/runs/49073608680/job/150952524980) | [16 s](https://github.com/getfloo/floo-cli/actions/runs/49073608702/job/150952525109) |

The four GitHub job windows total 60 seconds. At [0.0025 credits per minute](https://getfloo.com/docs/guides/github-actions-runners#runner-rates), that gives 0.0025 modeled credits for four successful builds. This excludes the plan fee, queue time and VM time outside the windows.

On an [earlier tag](https://github.com/getfloo/floo-cli/actions/runs/47167446675), GitHub ran a 16-second build and a 19-second publish job on `ubuntu-latest`. The download and PyPI publish steps passed. That tag used a [different revision](https://github.com/getfloo/floo-cli/blob/1652c98d21df02952babc71af0c7f4d87cc4a574/.github/workflows/langchain-floo.yml). It gives no speed comparison or evidence of publication on Floo.

### Check the split locally

For an approved trial on same-repository PRs, replace only `jobs.build.runs-on` with this line.

```yaml
runs-on: ${{ github.event_name == 'pull_request' && github.event.pull_request.head.repo.full_name == github.repository && 'floo-2vcpu-4gib-ubuntu-2404' || 'ubuntu-latest' }}
```

Set `jobs.publish.runs-on` to `ubuntu-latest`. Fork PRs, tag builds and manual builds also select GitHub. Keep existing triggers, approvals and the artifact handoff. Check the [registered PyPI publisher](https://docs.pypi.org/trusted-publishers/adding-a-publisher/) against the repository, workflow filename and configured environment. Give only the publishing job [`id-token: write`](https://docs.pypi.org/trusted-publishers/using-a-publisher/).

Replay the [selected records](python_jobs.json) offline with Python 3.10+ from the example repository root.

```bash
python3 -B runner-jobs/access/python_routes.py
python3 -B runner-jobs/access/test_python_routes.py
```

With PyYAML available, append `--workflow` and the path to a local workflow to the first command. The check compares two parsed values for jobs named `build` and `publish`. Equivalent expressions with different text fail. Review triggers, permissions, environment protection and the files to publish separately. No command dispatches a job or contacts PyPI.
