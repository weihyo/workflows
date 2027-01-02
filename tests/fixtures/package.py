"""Package each fixture's built program with the release identity."""

import json
import os
import sys
from pathlib import Path
from zipfile import ZipFile

program = Path(sys.argv[1])
archive = Path(os.environ["RELEASE_DIR"]) / f"{Path.cwd().name}.zip"
identity = {key: os.environ[f"RELEASE_{key}"] for key in ("VERSION", "REVISION", "TARGET")}
with ZipFile(archive, "x") as package:
    package.write(program, program.name)
    package.writestr("release.json", json.dumps(identity))
