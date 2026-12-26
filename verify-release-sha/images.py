"""Compare two local OCI manifests and the release's build history separately."""
import hashlib
import json
import unittest
from dataclasses import dataclass


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def manifest(service, endpoint="test"):
    # A deterministic, zero-layer OCI example. No registry or executable image.
    config = encode({
        "architecture": "amd64", "os": "linux",
        "rootfs": {"type": "layers", "diff_ids": []},
        "config": {"Env": ["SERVICE=" + service, "ENDPOINT=" + endpoint]},
    })
    return encode({
        "schemaVersion": 2, "mediaType": "application/vnd.oci.image.manifest.v1+json",
        "config": {"mediaType": "application/vnd.oci.image.config.v1+json",
                   "size": len(config), "digest": digest(config)},
        "layers": [],
    })


@dataclass(frozen=True)
class Capture:
    # Independently collected platform manifests keyed by service, outside Floo JSON.
    deploy_id: str
    manifests: dict[str, bytes]


def check(release, live_id, steps_for, steps, tested, running, expected_sha):
    if not (tested.deploy_id and live_id and expected_sha
            and release.get("source_deploy_id") == tested.deploy_id
            and release.get("commit_sha") == expected_sha
            and release.get("deploy_id") == live_id == running.deploy_id == steps_for):
        return "wrong deploy or commit"
    if [s.get("status") for s in steps if s.get("name") == "build_image"] != ["skipped"]:
        return "no proof of a skipped build"
    for capture in (tested, running):
        if set(capture.manifests) != {"web", "worker"}:
            return "incomplete service evidence"
        for raw in capture.manifests.values():
            if json.loads(raw).get("mediaType") != "application/vnd.oci.image.manifest.v1+json":
                return "need platform manifests"
    for service, raw in tested.manifests.items():
        if digest(raw) != digest(running.manifests[service]):
            return "different image"
    return "matched"


class ImageTest(unittest.TestCase):
    def setUp(self):
        self.dev = Capture("dev-7", {s: manifest(s) for s in ("web", "worker")})
        self.prod = Capture("prod-8", dict(self.dev.manifests))
        self.release = dict(source_deploy_id="dev-7", deploy_id="prod-8", commit_sha="a"*40)

    def audit(self, *statuses, steps_for="prod-8"):
        steps = [dict(name="build_image", status=s) for s in statuses]
        return check(self.release, "prod-8", steps_for, steps, self.dev, self.prod, "a"*40)

    def test_match(self):
        self.assertEqual(self.audit("skipped"), "matched")

    def test_same_bytes_after_rebuild(self):
        self.prod.manifests["web"] = manifest("web")
        self.assertEqual(digest(self.dev.manifests["web"]), digest(self.prod.manifests["web"]))
        self.assertEqual(self.audit("success"), "no proof of a skipped build")

    def test_worker_drift_or_absence(self):
        self.prod.manifests["worker"] = manifest("worker", "prod")
        self.assertEqual(self.audit("skipped"), "different image")
        del self.prod.manifests["worker"]
        self.assertEqual(self.audit("skipped"), "incomplete service evidence")

    def test_index_is_not_a_platform_manifest(self):
        self.prod.manifests["web"] = encode({"mediaType": "application/vnd.oci.image.index.v1+json"})
        self.assertEqual(self.audit("skipped"), "need platform manifests")

    def test_missing_or_ambiguous_history(self):
        for statuses in ([], ["skipped", "success"], ["failed"]):
            self.assertEqual(self.audit(*statuses), "no proof of a skipped build")

    def test_wrong_deploy(self):
        self.assertEqual(self.audit("skipped", steps_for="prod-9"), "wrong deploy or commit")
        self.release["source_deploy_id"] = "dev-6"
        self.assertEqual(self.audit("skipped"), "wrong deploy or commit")


if __name__ == "__main__":
    unittest.main(verbosity=2)
