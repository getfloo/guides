# Did a multi-stage build produce the same Linux image?

Use Python 3.10+ and Docker Buildx with the [OCI exporter](https://docs.docker.com/build/exporters/oci-docker/). From the repository root run

```bash
python3 -B runner-jobs/image/check.py
```

Two scratch stages copy a synthetic report. The script exports three local archives, checks the linux/amd64 manifest, config and layer, and reads the report bytes. The first two manifest digests must match. A separate input directory changes 17 to 18 and must produce a new digest. No registry login, push, process in the image or hosted job is involved.

For your own build, pin the base image digests, Buildx version, platforms and inputs. Record the target platform manifest separately from the index. [Provenance can add manifests to the index](https://docs.docker.com/build/metadata/attestations/). Keep attestations enabled. Compare the actual file or run a smoke test too.

A PR trial can stop at export. Only a separately authorized release should publish. Verify [the published digest in GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) before moving traffic. A local digest cannot prove a registry push succeeded.
