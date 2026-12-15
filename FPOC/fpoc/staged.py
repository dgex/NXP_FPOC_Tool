"""Run one verified NXP script from a temporary copy of the selected vendor files."""

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .vendor import Components

LINE = re.compile(r"^([A-Z][A-Z0-9_]*)(?:\[([^\]]+)\])?(=|: )(.*)$")


def run(script, args, extra=(), local=None, timeout=60, env=None):
    """Stage verified scripts (plus FPOC files in `local`) and run one.

    Return (code, stdout, stderr). Exit code 2 is a usage or input error.
    """
    components = Components()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "nxp"
        components.stage({script, *extra}, root)
        for name, source in (local or {}).items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(Path(source).read_bytes())
        environment = {k: v for k, v in os.environ.items() if not k.startswith("BOARDMIG_")}
        environment.update(env or {})
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(root / script), *map(str, args)],
            cwd=tmp,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    if result.returncode == 2:
        message = (result.stderr.strip() or result.stdout.strip()).splitlines()
        errors = [m for m in message if m.startswith(("ERROR", "USAGE_ERROR"))]
        raise ValueError((errors or message or [f"{script} usage error"])[-1])
    return result.returncode, result.stdout, result.stderr


def parse(text):
    """Collect KEY=VALUE lines. Indented continuation lines are ignored.

    KEY[n]=VALUE with a number n becomes a list, KEY[ID]=VALUE a mapping, and
    KEY[CODE]: message (ERROR, WARN, ALLOWED, ...) a list of {code, message}.
    Lists are named by the plural of KEY; WAIVED, ALLOWED and INHERITED keep their form.
    """
    out = {}
    for raw in text.splitlines():
        match = LINE.match(raw.rstrip())
        if not match:
            continue
        key, index, separator, value = match.groups()
        name = key.lower()
        plural = name if name.endswith("ed") else name + "s"
        if index is None:
            if separator == "=":
                out[name] = value
        elif separator == ": ":
            out.setdefault(plural, []).append({"code": index, "message": value})
        elif index.isdigit():
            out.setdefault(plural, []).append(value)
        else:
            out.setdefault(plural, {})[index] = value
    return out
