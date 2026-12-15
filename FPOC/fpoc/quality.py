"""Quality gates from the unmodified NXP Board Migrator scripts.

Stub scan, compiler warning gate and build registration check for firmware/ROLE,
deviation records with recorded user approvals, and the effective coding
guidelines. Files seeded from an SDK example or an FPOC starter count as the
original source, so findings already present there are reported as inherited.
"""

import datetime
import json
import tempfile
from pathlib import Path

from . import workspace
from .catalog import inside
from .debug import target
from .project import fingerprint, load_json
from .sdk import project_sdk
from .seeds import origins
from .staged import parse, run
from .vendor import resource_path

SCRIPTS = "board-migrator/scripts/"
STUBS = SCRIPTS + "stub_scan.py"
WARNINGS = SCRIPTS + "warning_gate.py"
REGISTRATION = SCRIPTS + "check_registration.py"
DEVIATIONS = SCRIPTS + "deviations.py"
GUIDELINES = SCRIPTS + "guidelines.py"
DEFAULT_GUIDELINE = "board-migrator/references/guidelines/embedded_c_guidelines.md"
LIBRARIES = {SCRIPTS + name for name in ("carry_in.py", "structure_check.py", "deviations.py")}
SHIM = {SCRIPTS + "journal.py": Path(__file__).with_name("_journal.py")}
GATES = ("stubs", "warnings", "registration")
LIST_CAP = 20
GUIDELINE_FORMATS = {".md", ".txt"}


def paths(root, role):
    logs = "logs" if (root / workspace.MARKER).is_file() else "build"
    return {
        "firmware": inside(root, f"firmware/{role}"),
        "log": inside(root, f"{logs}/{role}.log"),
        "commands": inside(root, f"build/{role}.compile_commands.json"),
        "reports": inside(root, f"checks/{role}"),
        "deviations": inside(root, f"deviations/{role}"),
    }


def require_current_build(root):
    record = inside(root, "build/build.json")
    if not record.is_file():
        raise ValueError("No build record. Run build before the warning and registration gates")
    if load_json(record)["inputs"] != fingerprint(root):
        raise ValueError("The build is stale. Rebuild before the warning and registration gates")


def trimmed(result):
    """Keep the counts and the first findings of each list."""
    for key, value in list(result.items()):
        if isinstance(value, list) and len(value) > LIST_CAP:
            result[key] = value[:LIST_CAP]
            result[key + "_omitted"] = len(value) - LIST_CAP
    return result


def stage_origins(root, t, folder):
    """Write the seeded originals and an adapt-only layer map. Return (source, map, note)."""
    try:
        files = origins(t, project_sdk(root))
    except (OSError, ValueError) as error:
        return None, None, f"Seed origin unavailable ({error}). Seeded code counts as authored"
    source = folder / "source"
    for name, data in files.items():
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        (source / name).write_bytes(data)
    layer_map = folder / "layer_map.json"
    entries = [{"path": name, "action": "adapt"} for name in sorted(files)]
    layer_map.write_text(json.dumps({"files": entries}), "utf8")
    return source, layer_map, None


def gate(root, brief, role=None, only=None, files=()):
    selected = (only,) if only else GATES
    if set(selected) - {"stubs"}:
        require_current_build(root)
    roles = [target(brief, role)] if role else brief.targets
    results = []
    for t in roles:
        p = paths(root, t.role)
        p["reports"].mkdir(parents=True, exist_ok=True)
        p["deviations"].mkdir(parents=True, exist_ok=True)
        common = ["--out", p["deviations"].resolve(), "--project", p["firmware"].resolve()]
        entry = {"role": t.role}
        with tempfile.TemporaryDirectory() as tmp:
            source, layer_map, note = stage_origins(root, t, Path(tmp))
            seeded = ["--source", source, "--layer-map", layer_map] if source else []
            if note:
                entry["note"] = note
            if "stubs" in selected:
                args = [*common, *seeded, "--report", p["reports"].resolve() / "stub_scan.md"]
                if files:
                    args += ["--files", *files]
                code, text, _ = run(STUBS, args, LIBRARIES, SHIM)
                entry["stubs"] = {**trimmed(parse(text)), "passed": code == 0}
            if "warnings" in selected:
                args = [*common, *seeded, "--log", p["log"].resolve()]
                args += ["--deviations", p["deviations"].resolve() / "deviations.md"]
                args += ["--report", p["reports"].resolve() / "warning_gate.md"]
                if p["commands"].is_file():
                    args += ["--compile-commands", p["commands"].resolve()]
                code, text, _ = run(WARNINGS, args, LIBRARIES | {STUBS}, SHIM)
                entry["warnings"] = {**trimmed(parse(text)), "passed": code == 0}
            if "registration" in selected:
                args = [*common, "--report", p["reports"].resolve() / "registration.md"]
                if p["commands"].is_file():
                    args += ["--compile-commands", p["commands"].resolve()]
                code, text, _ = run(REGISTRATION, args, LIBRARIES | {STUBS}, SHIM)
                entry["registration"] = {**trimmed(parse(text)), "passed": code == 0}
        entry["passed"] = all(entry[g]["passed"] for g in selected)
        results.append(entry)
    return {"roles": results, "passed": all(r["passed"] for r in results)}


def deviations(root, brief, role=None):
    results = []
    for t in [target(brief, role)] if role else brief.targets:
        folder = paths(root, t.role)["deviations"]
        code, text, _ = run(DEVIATIONS, ["--out", folder.resolve(), "list"], local=SHIM)
        results.append({"role": t.role, **parse(text), "passed": code == 0})
    return {"roles": results, "passed": all(r["passed"] for r in results)}


def approve(root, brief, record, answer, role=None):
    """Record the user's verbatim answer for one deviation, bound to its current hash."""
    if not answer.strip():
        raise ValueError("Record the user's answer verbatim")
    t = target(brief, role)
    folder = paths(root, t.role)["deviations"]
    listing = deviations(root, brief, t.role)["roles"][0]
    entry = (listing.get("devs") or {}).get(record)
    if entry is None:
        raise ValueError(f"No deviation {record} in {folder / 'deviations.md'}")
    digest = entry.split("hash=", 1)[1].split()[0]
    event = {
        "type": "decision",
        "ts": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "payload": {
            "topic": "deviation:" + record,
            "question": f"record {digest}",
            "answer": answer.strip(),
        },
    }
    with (folder / "approvals.jsonl").open("a", encoding="utf8") as stream:
        stream.write(json.dumps(event) + "\n")
    after = deviations(root, brief, t.role)["roles"][0]
    return {"role": t.role, "record": record, "status": after["devs"][record].split()[0]}


def guidelines(root, extra=()):
    folder = root / "guidelines"
    files = []
    if folder.is_dir():
        files = sorted(
            p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in GUIDELINE_FORMATS
        )
    files += [Path(f) for f in extra]
    output = inside(root, "checks/effective_guidelines.md")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        args = ["--out", tmp, "resolve", "--output", output.resolve()]
        for f in files:
            args += ["--file", f.resolve()]
        code, text, _ = run(GUIDELINES, args, {DEFAULT_GUIDELINE}, SHIM)
    result = parse(text)
    result["guidelines_default"] = str(resource_path(DEFAULT_GUIDELINE))
    result["passed"] = code == 0
    return result
