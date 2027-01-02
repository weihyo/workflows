"""Run the delivered program in isolation without relying on the build tree."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

archive = Path(os.environ["RELEASE_DIR"]) / f"{Path.cwd().name}.zip"
with ZipFile(archive) as package, TemporaryDirectory() as tmp:
    identity = json.loads(package.read("release.json"))
    for key in ("VERSION", "REVISION", "TARGET"):
        if identity[key] != os.environ[f"RELEASE_{key}"]:
            sys.exit(f"Wrong {key} in {archive}")

    program = Path(tmp, sys.argv[1])
    program.write_bytes(package.read(program.name))
    program.chmod(0o755)
    output = subprocess.check_output([*sys.argv[2:], str(program)], cwd=tmp, text=True)
    if output.strip() != "5":
        sys.exit(f"Unexpected output from delivered program: {output!r}")
