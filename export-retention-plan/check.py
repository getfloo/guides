"""Preview expiration and preserve files that active records reference."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory


def plan(objects, references, cutoff):
    return sorted(name for name, created in objects.items()
                  if created < cutoff and name not in references)


cutoff = date(2026, 7, 1)
objects = {"old.csv": date(2026, 6, 20), "still-referenced.csv": date(2026, 6, 19),
           "on-boundary.csv": cutoff, "new.csv": date(2026, 7, 2)}
active = {"still-referenced.csv"}

with TemporaryDirectory() as temp:
    root = Path(temp)
    for name in objects:
        (root / name).write_text("synthetic bytes")
    deletions = plan(objects, active, cutoff)
    assert deletions == ["old.csv"]
    print("Dry run:", deletions)
    assert len(list(root.iterdir())) == 4
    for item in deletions:
        if item not in active:
            (root / item).unlink()
    assert {p.name for p in root.iterdir()} == {"still-referenced.csv", "on-boundary.csv", "new.csv"}
    print("Removed only the old unreferenced export; cutoff and referenced files kept.")
