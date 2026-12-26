# Did a multi-stage build produce the same Linux image?

Use Python 3.10+ and Docker Buildx with the [OCI exporter](https://docs.docker.com/build/exporters/oci-docker/). From the repository root run

```bash
python3 -B runner-jobs/image/check.py
```

Two scratch stages copy a synthetic report. The script exports three local archives, checks the linux/amd64 manifest, config and layer, and reads the report bytes. The first two manifest digests must match. A separate input directory changes 17 to 18 and must produce a new digest. No registry login, push, process in the image or hosted job is involved.

For your own build, pin the base image digests, Buildx version, platforms and inputs. Record the target platform manifest separately from the index. [Provenance can add manifests to the index](https://docs.docker.com/build/metadata/attestations/). Keep attestations enabled. Compare the actual file or run a smoke test too.

A PR trial can stop at export. Only a separately authorized release should publish. Verify [the published digest in GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) before moving traffic. A local digest cannot prove a registry push succeeded.

## Will the next Docker build reuse downloaded packages?

A layer hit skips the install step. To test the package cache, change the lockfile so the step runs again. Check which unchanged files the installer reads from the cache. A successful command alone tells you little about reuse.

### What ran in public CI?

In [Astral’s uv example](https://github.com/astral-sh/uv-docker-example/actions/runs/39652290754), the [workflow](https://github.com/astral-sh/uv-docker-example/blob/694c26ad90e4cee1d42f4575dc850a4ae056828b/.github/workflows/ci.yaml#L33-L40) selects `type=gha` for the multistage build. The [Dockerfile](https://github.com/astral-sh/uv-docker-example/blob/694c26ad90e4cee1d42f4575dc850a4ae056828b/multistage.Dockerfile#L18-L24) mounts `/root/.cache/uv` during `uv sync`. The [build and export step](https://github.com/astral-sh/uv-docker-example/actions/runs/39652290754/job/119403458955) took 15 seconds. A [second job](https://github.com/astral-sh/uv-docker-example/actions/runs/39652290754/job/119404271823) downloaded the image artifact and passed its command-line test. Neither result measures package reuse.

[Docker documents the default](https://docs.docker.com/build/ci/github-actions/cache/). The GitHub Actions exporter leaves out cache mount contents. A fresh [Floo runner](https://getfloo.com/docs/guides/github-actions-runners) can build from empty mounts. For managed mount reuse across jobs, compare [Blacksmith’s Docker builder](https://docs.blacksmith.sh/blacksmith-caching/docker-builds) and [Depot Container Builds](https://depot.dev/resources/guides/how-can-i-speed-up-docker-builds-in-github-actions). A runner label alone does not configure a persistent builder.

### Check the three cases locally

Use Python 3.10+, a local Linux Docker engine (x64 or Arm64), Buildx with its Docker driver and an existing `alpine:3.22` image matching the engine architecture. Run from the repository root.

```bash
docker image inspect alpine:3.22 --format '{{.Os}}/{{.Architecture}}'
python3 -B runner-jobs/image/mounts.py
python3 -B runner-jobs/image/test_mounts.py
```

The [probe](mounts.py) uses synthetic files A and B. Each execution of the [installer](install.sh) writes a fresh ID. A cached layer returns the previous ID. The installer counts a file only when its bytes match the source.

| Input | Evidence | Output |
| --- | --- | --- |
| A, then A again | Same execution ID on repeat | A |
| Add B on the same mount | New ID, one file reused | AB |
| Force the same install on a fresh mount | New ID, zero files reused | AB |
| Replace A with C under the same key on the original mount | New ID, B reused | CB |

The control changes an environment value to force execution on the fresh mount. Both mounts have unique IDs for this trial. The build steps run with networking off. The script removes its temporary files and leaves the builder’s normal cache for garbage collection. It performs no registry push or GitHub cache transfer. The results apply to one local builder. They do not measure provider performance or persistence.

For a real trial, count downloads and compare the installed output after the same lockfile edit on each builder. Keep a cold build in the test. [BuildKit can reclaim cache contents](https://docs.docker.com/reference/dockerfile/#run---mounttypecache).
