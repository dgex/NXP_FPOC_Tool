"""FPOC stand-in for Board Migrator's journal.py, staged next to the NXP scripts.

FPOC keeps no migration journal. This module only lets the unmodified NXP
scripts read the deviation approvals that `fpoc deviations approve` records in
<out>/approvals.jsonl. Every event the scripts try to append is dropped.
"""

import json
import os

APPROVALS = "approvals.jsonl"


class Journal:
    def __init__(self, out):
        self.path = os.path.join(str(out), APPROVALS)

    def exists(self):
        return os.path.isfile(self.path)

    def read(self):
        events = []
        with open(self.path, encoding="utf-8") as stream:
            for line in stream:
                if line.strip():
                    events.append(json.loads(line))
        return events, [], None

    def append(self, *args, **kwargs):
        return None


def tree_hash(*args, **kwargs):
    return None


def norm_path(base, path):
    return path
