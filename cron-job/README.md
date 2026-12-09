# Missing cron output

[Read the Floo guide](https://getfloo.com/docs/guides/cron-job-did-not-run).

Run from a clone of this repository with Docker and Python 3.11+:

```bash
bash cron-job/check.sh
```

The missing script fails. The command from the corrected image prints and writes a report with two rows and a total of 25. This tests the job command, not the Floo scheduler.
