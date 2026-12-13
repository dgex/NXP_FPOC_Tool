"""Validate a locally supplied Board Migrator release before loading its files."""

import hashlib
import io
import zipfile
from pathlib import Path

ARCHIVE_SHA = "9383879da4a6c428b508a5074c808ac7a1d1bc5b2238c2da1d549b4efa96379e"
ROOT = "board-migrator-1.0.0/skills/"
SOURCE = "Board-Migrator-1.0.0.zip"
BUNDLE = Path("vendor") / SOURCE
NOTICES = ("LICENSE.txt", "LICENSE_ADDENDUM.txt", "SBOM-board-migrator.spdx.json")


def verify_bundle(root):
    """Ensure the source archive and the separately visible NXP notices match."""
    folder = root / BUNDLE.parent
    with verified(folder / SOURCE) as z:
        for item in NOTICES:
            if (folder / item).read_bytes() != z.read("board-migrator-1.0.0/" + item):
                raise ValueError(f"Bundled NXP notice differs from the original: {item}")


def verified(path):
    blob = Path(path).read_bytes()
    if hashlib.sha256(blob).hexdigest() != ARCHIVE_SHA:
        raise ValueError(
            "Unrecognized Board Migrator archive. Expected the reviewed NXP 1.0.0 release"
        )
    return zipfile.ZipFile(io.BytesIO(blob))
