"""Exercise both single- and multiple-artifact downloads."""

import json
import os
from pathlib import Path

matrix = [{"runner": "ubuntu-latest", "target": "linux"}]
if Path.cwd().name == "mise-python":
    matrix.append({"runner": "windows-latest", "target": "windows"})
Path(os.environ["RELEASE_PLAN"]).write_text(json.dumps(matrix), encoding="utf-8")
