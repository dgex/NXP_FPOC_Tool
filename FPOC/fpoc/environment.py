"""Per-workspace tool locations. Explicit environment variables take precedence."""

import json
import os
from pathlib import Path

SETTINGS = Path(".fpoc/paths.json")


def configure(sdk, docs, west_bin, armgcc):
    paths = {"FPOC_SDK": sdk, "FPOC_DOCS": docs, "FPOC_WEST_BIN": west_bin, "ARMGCC_DIR": armgcc}
    SETTINGS.parent.mkdir(exist_ok=True)
    SETTINGS.write_text(
        json.dumps({k: str(v.resolve()) for k, v in paths.items() if v}, indent=2) + "\n", "utf8"
    )


def load_paths(shared=None):
    for file in [SETTINGS, *([shared / SETTINGS] if shared else [])]:
        if not file.exists():
            continue
        paths = json.loads(file.read_text("utf8"))
        for key in ("FPOC_SDK", "FPOC_DOCS", "FPOC_WEST_BIN", "ARMGCC_DIR"):
            if key in paths:
                os.environ.setdefault(key, paths[key])
    search = []
    if os.getenv("FPOC_WEST_BIN"):
        search.append(os.environ["FPOC_WEST_BIN"])
    if os.getenv("ARMGCC_DIR"):
        search.append(str(Path(os.environ["ARMGCC_DIR"]) / "bin"))
    os.environ["PATH"] = os.pathsep.join([*search, os.environ["PATH"]])
