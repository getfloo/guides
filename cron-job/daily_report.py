import json
from pathlib import Path

report = {"rows": 2, "total": sum((10, 15))}
Path("/tmp/daily-report.json").write_text(json.dumps(report))
print(json.dumps(report))
