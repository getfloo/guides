"""Recover a static page task from a saved checkpoint in a fresh browser process."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright


with TemporaryDirectory() as temp, sync_playwright() as p:
    root = Path(temp)
    a, b = root / "a.html", root / "b.html"
    a.write_text('<main id="result">first</main><a href="b.html">next</a>')
    b.write_text('<main id="result">second</main>')
    first = p.chromium.launch()
    try:
        page = first.new_page()
        page.goto(a.as_uri())
        output = page.locator("#result").inner_text().encode()
        marker = {"next": "b.html", "first_sha256": sha256(output).hexdigest()}
        (root / "checkpoint.json").write_text(json.dumps(marker))
    finally:
        first.close()
    second = p.chromium.launch()
    try:
        saved = json.loads((root / "checkpoint.json").read_text())
        page = second.new_page()
        page.goto((root / saved["next"]).as_uri())
        assert page.locator("#result").inner_text() == "second"
        assert saved["first_sha256"] == sha256(b"first").hexdigest()
    finally:
        second.close()
print("Fresh Chromium process resumed at b.html; first-page output hash verified.")
