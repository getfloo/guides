"""Check an inspection evidence queue through retry, access, and expiration."""
from hashlib import sha256

assignments = {"inspection-1": "reviewer-a"}
items = {}
photos = {}
photo_hash = sha256(b"synthetic inspection bytes").hexdigest()


def enqueue(inspection_id, digest, expires):
    if inspection_id in items:
        assert items[inspection_id]["digest"] == digest
        return
    photos[inspection_id] = b"synthetic inspection bytes"
    items[inspection_id] = {"digest": digest, "expires": expires}


def can_read(inspection_id, user, now):
    return user == assignments.get(inspection_id) and now < items[inspection_id]["expires"]


def expire(now):
    for key, item in items.items():
        if now >= item["expires"]:
            photos.pop(key, None)


enqueue("inspection-1", photo_hash, 20)
enqueue("inspection-1", photo_hash, 20)
assert len(items) == 1 and len(photos) == 1
assert can_read("inspection-1", "reviewer-a", 19)
assert not can_read("inspection-1", "reviewer-b", 19)
assert not can_read("inspection-1", "reviewer-a", 20)
expire(20)
assert len(items) == 1 and not photos
print("Assigned reviewer allowed before expiry; duplicate skipped; evidence removed at expiry.")
