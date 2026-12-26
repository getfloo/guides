# Did the Laravel worker finish? Will the Nuxt migration run?

Run both examples from the repository root with Bash and Docker Desktop or a local Linux Docker engine with BuildKit.

```bash
bash framework-release/setup.sh
```

The first build downloads public images, Alpine packages, the Laravel scaffold and locked application dependencies. Keep the Dockerfiles and both dotfiles named .dockerignore. Use a local Docker context. No PHP, Node, Postgres installation, app credentials or database URL is needed.

Run a single test or change versions with these commands.

```bash
bash framework-release/setup.sh laravel
bash framework-release/setup.sh nuxt
PG_MAJOR=17 NODE_MAJOR=22 bash framework-release/setup.sh
```

The default pair is Postgres 19.0 and Node 24 Alpine. Alternatives are Postgres 17.11 and Node 22 slim. Both database versions are upstream Docker images. These tests exercise application behavior on local Linux containers. They do not measure a hosted service, pooler, wake time or provider performance. The Dockerfiles pin the base images by digest. Application dependencies use lockfiles. Alpine system package updates and the package registries still affect a clean build.

## Why did the queue drain without a receipt?

The producer queues one synthetic receipt per case. A new worker process uses a separate configuration. Only the encrypted job implements [ShouldBeEncrypted](https://laravel.com/docs/13.x/queues#encrypted-jobs). The harness generates temporary keys and checks the queue, the failure type and the handler's row on the producer database.

| Case | Pending | Failed | Receipt |
| --- | ---: | ---: | ---: |
| Matching database and key | 0 | 0 | 1 |
| Wrong key, one attempt | 0 | 1 | 0 |
| Worker polling a second database | 1 | 0 | 0 |
| Same job after starting a worker on the producer database | 0 | 0 | 1 |
| Unencrypted control with the wrong key | 0 | 0 | 1 |

The plain job succeeds with the wrong key. The encrypted job records two retries, then lands in `failed_jobs` with a decryption exception on attempt three. The test uses fresh PHP processes and a database queue, with no fallback keys or HTTP producer.

The handler has written zero receipts at that point. The test restores the original key and retries that failed UUID once. It checks the attempt counter was reset, runs a worker and expects `Recovered the original failed job with one receipt`. For a real queue, reconcile any prior side effects before retrying. The wrong-database case needs no retry command. A worker pointed at the correct database picks up the pending job.

For a [Laravel worker on Floo](https://getfloo.com/docs/build/laravel#5-run-the-queue-and-scheduled-commands), check that the worker and web service target the same environment, database and queue. Confirm both services received the intended APP_KEY without printing it. Restart the worker after configuration changes. Check for an existing handler receipt before retrying.

## Does the final Nuxt image contain the migration?

For each target the harness runs a [Nuxt server](https://nuxt.com/docs/4.x/getting-started/deployment), checks HTML, JSON and static content over loopback, then runs the migration in a new container with the exact same image ID.

| Target | Additional files | Expected migration result |
| --- | --- | --- |
| server | .output only | Missing migrate.mjs |
| script | Script | Missing postgres package |
| runner | Script and driver | Missing migrations/001.sql |
| complete | Script, driver and SQL | Two runs leave one receipt |

All four targets must serve three HTTP 200s with the expected response bodies. Each failure must match the expected error and leave the table absent. The complete target uses deliberately repeatable SQL. Other migrations need their own replay checks.

For a [Nuxt deployment on Floo](https://getfloo.com/docs/build/nuxt#2-initialize-the-floo-config), run the exact migrate_command on an isolated database with the final image. Check a database result in addition to app health.

## Isolation and cleanup

After building, the test containers run with external networking off. Postgres accepts connections on a private Unix socket, with trust authentication limited to the disposable environment. The harness removes its database, socket volume and temporary tags on exit. Docker retains downloaded base images and build cache. The harness exits nonzero on an unexpected outcome.
