"""Use a retained payload and verified lifecycle before restarting a worker."""
from hashlib import sha256


def recover(status, artifact, expected):
    if artifact is None or sha256(artifact).hexdigest() != expected:
        return "review_checkpoint"
    return {"paused":"request_same_worker_resume", "ended":"start_new_worker"}.get(
            status, "inspect_lifecycle")


artifact=b"checkpoint ready"
expected=sha256(artifact).hexdigest()
assert recover("paused",artifact,expected) == "request_same_worker_resume"
assert recover("ended",artifact,expected) == "start_new_worker"
assert recover("unknown",artifact,expected) == "inspect_lifecycle"
assert recover("ended",b"incomplete",expected) == "review_checkpoint"
print("Recovery distinguishes paused, ended and unknown; invalid artifact blocks either path.")
