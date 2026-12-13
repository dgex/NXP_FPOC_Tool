"""Integrity checks for the selected, unmodified NXP sources and data."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "vendor"
INDEX_SHA = "7a381b1441b701b2d05716f5e3ba51fd6ba65593b42c8feaea5c658cf8209cac"
PINS = "pin-clock-config/"
DATA = PINS + "data/"


class Components:
    def __init__(self, root=None):
        self.root = ROOT if root is None else root
        raw = (self.root / "files.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != INDEX_SHA:
            raise ValueError("Unexpected NXP file index. Restore the release")
        self.files = json.loads(raw)

    def read(self, name):
        expected = self.files[name]
        raw = (self.root / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError(f"NXP component changed: {name}")
        return raw

    def verify_all(self):
        for name in self.files:
            self.read(name)
        return len(self.files)

    def stage(self, names, folder):
        for name in names:
            target = folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.read(name))
