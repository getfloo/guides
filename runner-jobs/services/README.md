# Should I move a test job that starts four Docker services?

Check the service addresses, disk use and test report before you compare prices. A job can start its containers and still fail the test. Keep your existing runner if the images, checkout and temporary files exceed the new disk or your included minutes cover the work.

## Where does the database listen?

[GitHub Actions service containers](https://docs.github.com/en/actions/tutorials/use-containerized-services/use-docker-service-containers) have two address patterns.

| Test process | Service | Address from the test |
| --- | --- | --- |
| On the runner VM | MySQL with `ports: [3306]` | `127.0.0.1` and the assigned host port from `${{ job.services.mysql.ports[3306] }}` |
| In the job container | A service named `mysql` | `mysql:3306` on the shared Docker network |

In [Laravel’s workflow](https://github.com/laravel/framework/blob/770dd2e8a109ba17974fd41c41e1ec05d0dabea1/.github/workflows/tests.yml#L24-L89), PHP runs on the VM. MySQL uses a dynamic port. Redis, Memcached and DynamoDB Local have explicit host mappings. Keep the execution mode fixed when changing the runner label.

From the repository root with Python 3.10+, run the pricing replay and tests offline.

```bash
python3 -B runner-jobs/services/cost.py
python3 -B runner-jobs/services/cost.py --extra-seconds 116
python3 -B -m unittest discover -s runner-jobs/services
```

To check the job-container case locally, use a local Docker Engine on a Unix socket with `DOCKER_HOST` unset and the [Redis image](bridge.py) already cached.

```bash
python3 -B runner-jobs/services/bridge.py
```

Two containers share an internal bridge with no published ports. The client expects its own loopback connection to fail. It writes 17 to `cache:6379`, reads it back and checks cleanup. The script never pulls an image. It exercises Redis networking only. Test your app’s driver, credentials and migrations separately.

## How much does one passing test job cost?

Four selected [public job records](jobs.json) cover PHP 8.4, PHPUnit 13.0.3 and `prefer-stable` on GitHub’s `ubuntu-26.04`. Each row is the first attempt on a different commit. The two [workflow](https://github.com/laravel/framework/blob/13fe8d3782707fea2fe8eba0b54f66aa4fb9d072/.github/workflows/tests.yml#L24-L64) [versions](https://github.com/laravel/framework/blob/770dd2e8a109ba17974fd41c41e1ec05d0dabea1/.github/workflows/tests.yml#L24-L72) differ in MySQL health retries and matrix settings. This sample illustrates billing arithmetic. It cannot identify the cause of the failures or estimate a failure rate.

| GitHub job | Initialize containers | Execute tests | Start to finish |
| --- | ---: | --- | ---: |
| [157747701114](https://github.com/laravel/framework/actions/runs/51087277246/job/157747701114) | 35 s | Cancelled | 184 s |
| [157753599864](https://github.com/laravel/framework/actions/runs/51088961430/job/157753599864) | 35 s | Failed | 171 s |
| [157760524640](https://github.com/laravel/framework/actions/runs/51090948504/job/157760524640) | 22 s | Passed | 148 s |
| [158730343717](https://github.com/laravel/framework/actions/runs/51375232751/job/158730343717) | 20 s | Passed | 146 s |

Container initialization succeeded four times and used 112 of 649 job-seconds. Count those seconds once. At unchanged billed durations on existing private plans after allowances, divide all four job costs by two passes.

| Four-vCPU Linux x64 | Disk | Per minute | Per passing job |
| --- | ---: | ---: | ---: |
| [Floo](https://getfloo.com/docs/guides/github-actions-runners#runner-rates) `floo-4vcpu-ubuntu-2404` | 16 GiB | 0.007 credits | 0.037858 credits |
| [Depot](https://depot.dev/docs/github-actions/runner-types) `depot-ubuntu-24.04-4` | 130 GB | $0.012 | $0.064900 |

At $1 per extra Floo credit and [per-second Depot pricing](https://depot.dev/pricing), adding 115 billed seconds to each Floo job still costs less. At 116, Floo reaches $0.064925 per pass. The model excludes plan fees and assumes the same outcomes. The public jobs ran on GitHub.

For a [private trial](https://getfloo.com/docs/guides/github-actions-runners#first-linux-job), use one trusted job that supports Ubuntu 24.04. Keep the commit and service images fixed. Check readiness, run a real query and require the expected assertions in the test report. Match [job charges](https://getfloo.com/docs/guides/github-actions-runners#job-receipt) for every attempt, including failed starts. The replay rejects missing steps and setup failures so they cannot masquerade as this sample. Restore the old label if the service check fails.
