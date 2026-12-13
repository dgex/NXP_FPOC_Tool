"""Run the installed FPOC CLI from the workspace without depending on PATH."""

import json
import os
import subprocess
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    marker = root / ".fpoc/workspace.json"
    engine = Path(json.loads(marker.read_text("utf8"))["engine"]) if marker.is_file() else root
    python = engine / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        raise SystemExit("Run the fpoc-installer skill before starting firmware work.")
    return subprocess.run(
        [str(python), "-I", "-m", "fpoc.cli", *sys.argv[1:]], cwd=root, check=False
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
