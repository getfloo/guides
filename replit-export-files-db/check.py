"""Reassemble a synthetic exported app with a database and a referenced upload."""
from hashlib import sha256
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

with TemporaryDirectory() as temp:
    root = Path(temp)
    source, target = root / "source", root / "restored"
    source.mkdir()
    target.mkdir()
    (source / "upload.txt").write_text("synthetic upload")
    with sqlite3.connect(source / "app.db") as db:
        db.execute("CREATE TABLE uploads(id INT, path TEXT)")
        db.execute("INSERT INTO uploads VALUES(7,'upload.txt')")
    (source / "app.py").write_text(
        "import sqlite3\nfrom pathlib import Path\nfrom hashlib import sha256\n"
        "with sqlite3.connect('app.db') as db:\n"
        "    row = db.execute('SELECT id,path FROM uploads').fetchone()\n"
        "print(row[0], sha256(Path(row[1]).read_bytes()).hexdigest())\n")
    archive = root / "export.zip"
    names = ("app.py", "app.db", "upload.txt")
    with zipfile.ZipFile(archive, "w") as bundle:
        for name in names:
            bundle.write(source / name, name)
    with zipfile.ZipFile(archive) as bundle:
        assert set(bundle.namelist()) == set(names)
        for name in names:
            (target / name).write_bytes(bundle.read(name))
    expected = f"7 {sha256(b'synthetic upload').hexdigest()}"
    for worktree in (source, target):
        result = subprocess.check_output([sys.executable, "app.py"], cwd=worktree,
                                         text=True, timeout=5).strip()
        assert result == expected
    print("Fresh export reproduced the same database row and referenced file hash.")
