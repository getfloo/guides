# Which repository needs Floo Runners for shared CI?

Connect the repository that starts the run. If `acme/store` calls a workflow in `acme/ci`, select `acme/store` in the Floo Runners installation. Access to the workflow file in `acme/ci` is a separate GitHub setting. GitHub uses [runners available to the caller](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations#how-reusable-workflows-use-runners) for reusable workflows under the same owner.

## Check both files offline

Run from the guides repository root with Bash, Git and [actionlint](https://github.com/rhysd/actionlint) 1.7.12.

```bash
bash runner-jobs/reusable/check.sh
```

The script copies the files into a temporary Git repository. The pair must pass together. Three edited callers must fail for putting `runs-on` next to `uses`, sending an unknown input and omitting a required input. This checks the interface. It cannot confirm repository access, evaluate the live event or start a job.

## Try one caller

The two templates are inactive. For a reviewed trial in one private, connected repository, place [caller.yml](caller.yml) and [reusable-check.yml](reusable-check.yml) directly under `.github/workflows/` on the default branch. Keep the filenames. The relative call uses both files at the same commit.

1. Dispatch **Try one reusable check** from that branch. Leave `use_floo` unchecked for GitHub. The caller passes a boolean through `inputs`. The called job maps it to one of two fixed labels.
2. After the first run finishes, select `use_floo` and repeat on the same commit. Both runs can cost money. The caller limits the trial to a private repository outside a fork. Both files request only read access to contents.
3. Compare the SHA and requested label for the `revision` job. Match its numeric GitHub job ID to the [Floo receipt](https://getfloo.com/docs/guides/github-actions-runners#job-receipt). The commit check alone cannot prove which runner took the job.

Keep existing required checks unchanged. Clear the input for the next GitHub run or remove both trial files. Clearing the input cannot move a job already queued.

For a shared repository, replace the local reference with `owner/repo/.github/workflows/reusable-check.yml@FULL_COMMIT_SHA` using its real path and reviewed commit. Confirm [GitHub access to the reusable workflow](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations#access-to-reusable-workflows) before investigating a queue. Move one caller at a time. The sample passes no deployment secrets.
