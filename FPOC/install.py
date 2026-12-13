"""Portable entry point. Run from any folder with Python 3.11 or newer."""

import os
import sys
from pathlib import Path

if __name__ == "__main__":
    if sys.version_info < (3, 11):  # noqa: UP036 - pre-install check on older interpreters
        raise SystemExit("FPOC setup requires Python 3.11 or newer")
    os.chdir(Path(__file__).resolve().parent)
    from fpoc.installer import entrypoint

    entrypoint()
