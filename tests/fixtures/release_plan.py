"""Use one Linux target per fixture for the release rehearsal."""

import json
import os
from pathlib import Path

matrix = [{"runner": "ubuntu-latest", "target": "linux"}]
Path(os.environ["RELEASE_PLAN"]).write_text(json.dumps(matrix), encoding="utf-8")
