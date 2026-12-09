# Keep reproducible rollout metadata

Run `python3 rollout-run-metadata/check.py` from the repo root. A stable run ID survives JSON key ordering, and separate input, image, and grader changes each produce a different ID. Image and grader digests are synthetic. No compute is provisioned.
