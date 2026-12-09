"""Reject writes over a local artifact byte budget and verify cleanup."""
from pathlib import Path
from tempfile import TemporaryDirectory


def write_artifact(root, name, chunks, limit):
    used = sum(p.stat().st_size for p in root.iterdir() if p.is_file())
    stage = root / (name + ".partial")
    destination = root / name
    if destination.exists():
        raise ValueError("artifact names must be unique")
    try:
        with stage.open("xb") as handle:
            for chunk in chunks:
                if used + len(chunk) > limit:
                    raise ValueError("artifact budget exceeded")
                handle.write(chunk)
                used += len(chunk)
        stage.replace(destination)
    finally:
        stage.unlink(missing_ok=True)


with TemporaryDirectory() as temp:
    root = Path(temp)
    write_artifact(root, "accepted", [b"x" * 1024] * 3, 4096)
    try:
        write_artifact(root, "too-large", [b"y" * 1024] * 2, 4096)
    except ValueError as exc:
        assert "budget" in str(exc)
    else:
        raise AssertionError("expected budget rejection")
    assert sorted(p.name for p in root.iterdir()) == ["accepted"]
    assert (root / "accepted").stat().st_size == 3072
    print("Kept 3072 bytes; rejected a write over 4096 bytes and removed its partial file.")
assert not root.exists()
