"""Shared helpers for FPOC Forge scripts.

Design rules that every module follows (they are what keeps token use low):
  * stdout is short KEY=VALUE lines plus at most a handful of finding lines;
    anything long goes to a file under ./fpoc/ and only its path is printed.
  * exit code 0 = pass, 1 = findings that block, 2 = usage / environment error.
  * nothing here guesses a hardware fact; every fact carries a `source`.
"""

import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

ART_DIR = "fpoc"          # artifact folder inside the workspace
STATE_FILE = "state.json"


def workspace(root=None):
    return Path(root or os.environ.get("FPOC_WORKSPACE") or os.getcwd()).resolve()


def art_dir(root=None, create=True):
    p = workspace(root) / ART_DIR
    if create:
        p.mkdir(parents=True, exist_ok=True)
    return p


def now():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def kv(**pairs):
    for k, v in pairs.items():
        if isinstance(v, (list, tuple)):
            v = ",".join(str(x) for x in v)
        print("%s=%s" % (k.upper(), v))


def die(msg, code=2):
    print("ERROR=%s" % msg)
    sys.exit(code)


def load_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=False)
        fh.write("\n")
    os.replace(str(tmp), str(path))


def sha256_file(path):
    path = Path(path)
    if not path.exists():
        return "missing"
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def read_text(path, limit=None):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(limit) if limit else fh.read()
    except OSError:
        return ""


class Findings:
    """Collects ERROR / WARN / INFO findings with stable codes."""

    LEVELS = ("ERROR", "WARN", "INFO")

    def __init__(self):
        self.items = []

    def add(self, level, code, msg, **ctx):
        assert level in self.LEVELS
        self.items.append({"level": level, "code": code, "msg": msg, **ctx})

    def count(self, level):
        return sum(1 for i in self.items if i["level"] == level)

    def print(self, max_lines=25, levels=("ERROR", "WARN")):
        shown = 0
        for lvl in levels:
            for i in self.items:
                if i["level"] != lvl:
                    continue
                if shown >= max_lines:
                    print("... %d more (see report)" % (len(self.items) - shown))
                    return
                where = (" [%s]" % i["id"]) if i.get("id") else ""
                print("%s[%s]%s %s" % (lvl, i["code"], where, i["msg"]))
                shown += 1

    def markdown_table(self):
        rows = ["| Level | Code | Item | Finding |", "|---|---|---|---|"]
        order = {l: n for n, l in enumerate(self.LEVELS)}
        for i in sorted(self.items, key=lambda x: order[x["level"]]):
            rows.append("| %s | %s | %s | %s |" % (
                i["level"], i["code"], i.get("id", ""), i["msg"].replace("|", "/")))
        return "\n".join(rows)
