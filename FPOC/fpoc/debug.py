"""Bounded runtime-debug helpers from the unmodified NXP Board Migrator scripts.

Fault decoding, the per-milestone debug budget, the runtime core-clock check and
the SVD lookup. Probe work stays with the `jlink` MCP server: these helpers only
read files and values that the agent already obtained through it.
"""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from .catalog import inside
from .project import digest, load_json
from .sdk import project_sdk
from .staged import parse, run
from .vendor import PINS

FAULT = "cortex-m-debug/decode_fault.py"
BUDGET = "mcu-runtime-debug/debug_budget.py"
SVD = "mcu-runtime-debug/svd_find.py"
CLOCK = PINS + "clock_runtime.py"
REFERENCES = Path(__file__).resolve().parents[1] / "vendor/cortex-m-debug/references"
REGISTERS = ("hfsr", "cfsr", "bfar", "mmfar", "sfsr", "sfar", "xpsr", "lr")
BUDGET_COMMANDS = ("start", "flash", "iteration", "check", "status", "summary")


def locate(elf, addresses):
    """Resolve addresses to file:line with the matching ELF, when addr2line is available."""
    tool = shutil.which("arm-none-eabi-addr2line")
    if not tool:
        return {"note": "arm-none-eabi-addr2line not found. Configure ARMGCC_DIR"}
    wanted = {name: f"0x{value & ~1:08x}" for name, value in addresses.items()}
    result = subprocess.run(
        [tool, "-f", "-C", "-e", str(elf), *wanted.values()],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if result.returncode:
        return {"note": (result.stderr.strip() or "addr2line failed")[-300:]}
    lines = result.stdout.splitlines()
    return {
        name: {"address": address, "function": lines[2 * i], "location": lines[2 * i + 1]}
        for i, (name, address) in enumerate(wanted.items())
        if 2 * i + 1 < len(lines)
    }


def number(text):
    text = str(text).strip()
    return int(text, 16) if text.lower().startswith("0x") else int(text)


def fault(registers, stacked, elf=None):
    args = []
    for name in REGISTERS:
        if registers.get(name) is not None:
            args += [f"--{name}", str(registers[name])]
    if stacked:
        args += ["--stacked", *map(str, stacked)]
    if not args:
        raise ValueError("Supply at least one fault register or the stacked frame")
    _, text, _ = run(FAULT, args)
    lines = [line for line in text.splitlines() if line.strip()]
    result = {
        "decode": lines[:-2] if lines[-1:] and "common-issues" in lines[-1] else lines,
        "references": {p.stem: str(p) for p in sorted(REFERENCES.glob("*.md"))},
        "next": "Resolve the stacked PC and LR with the matching ELF, then compare with "
        "references.common-issues",
    }
    if elf is not None:
        if not stacked:
            raise ValueError("Supply --stacked to resolve the faulting PC with --elf")
        try:
            values = {"pc": number(stacked[6]), "lr": number(stacked[5])}
        except ValueError as error:
            raise ValueError("Stacked words must be hex (0x...) or decimal") from error
        result["elf"] = {"path": str(elf), "sha256": digest(Path(elf).read_bytes())}
        result["locations"] = locate(elf, values)
    return result


def budget(root, command, milestone=None, **options):
    if command not in BUDGET_COMMANDS:
        raise ValueError(f"Use one of {', '.join(BUDGET_COMMANDS)}")
    folder = inside(root, "debug")
    args = ["--out", str(root.resolve()), "--dir", str(folder.resolve()), command]
    if command == "start":
        args += ["--max-iterations", str(options.get("max_iterations", 5))]
        args += ["--max-minutes", str(options.get("max_minutes", 15))]
        if options.get("force_new"):
            args.append("--force-new")
    if command == "iteration":
        args += ["--pc", options["pc"], "--serial-tail", options.get("serial_tail") or ""]
        if options.get("note"):
            args += ["--note", options["note"]]
    if milestone:
        args += ["--milestone", milestone]
    code, text, _ = run(BUDGET, args)
    result = parse(text)
    if result.get("summary"):
        result["summary"] = str(Path(result["summary"]).resolve())
    result["stop"] = code == 1
    return result


def target(brief, role):
    if role is None:
        if len(brief.targets) != 1:
            raise ValueError("Supply --role for a project with several targets")
        return brief.targets[0]
    for item in brief.targets:
        if item.role == role:
            return item
    raise ValueError(f"No target role {role}")


def image(root, role):
    elf = inside(root, f"build/{role}.elf")
    if not elf.is_file():
        raise ValueError(f"Missing {elf}. Run build first")
    sha = digest(elf.read_bytes())
    record = root / "build/build.json"
    built = load_json(record).get("images", {}).get(role) if record.is_file() else None
    return elf, {"path": str(elf), "sha256": sha, "matches_build_record": built == sha}


def clock_addr(root, brief, role=None):
    t = target(brief, role)
    elf, identity = image(root, t.role)
    code, text, _ = run(CLOCK, ["addr", "--elf", str(elf.resolve())], {PINS + "clock_check.py"})
    result = {"role": t.role, "elf": identity, **parse(text)}
    if code == 0:
        result["next"] = (
            "Halt after BOARD_InitBootClocks (for example at main), read 4 bytes at "
            "symbol_addr with the jlink read_memory tool, then run clock compare"
        )
    return result


def clock_compare(root, brief, role=None, hex_bytes=None, word=None, hz=None):
    t = target(brief, role)
    values = (("--hex", hex_bytes), ("--word", word), ("--hz", hz))
    given = [(flag, value) for flag, value in values if value is not None]
    if len(given) != 1:
        raise ValueError("Supply exactly one of --hex, --word or --hz")
    clocks = t.nxp.clocks if t.nxp else []
    manifest = {
        "board_map": {
            "clock_map": [
                {
                    "config": c.config,
                    "target": {"id": c.id, "hz": c.hz, "tol_pct": c.tol_pct, "core": c.core},
                }
                for c in clocks
            ]
        }
    }
    elf, identity = image(root, t.role)
    with tempfile.TemporaryDirectory() as tmp:
        plan = Path(tmp) / "clocks.json"
        plan.write_text(json.dumps(manifest), "utf8")
        flag, value = given[0]
        code, text, _ = run(
            CLOCK,
            ["compare", "--manifest", str(plan), flag, str(value), "--elf", str(elf.resolve())],
            {PINS + "clock_check.py"},
        )
    result = {"role": t.role, "elf": identity, **parse(text)}
    if result.get("result") == "skip":
        result["next"] = "Mark the core clock in nxp.clocks with core: true to enable this check"
    result["passed"] = code == 0 and result.get("result") == "pass"
    return result


def svd(root, brief, role=None, device=None, core=None):
    t = target(brief, role)
    board_core = t.board.partition("@")[2] or None
    part = (t.nxp.part if t.nxp else None) or t.package_id
    try:
        sdk = project_sdk(root).parent
    except ValueError:
        sdk = None
    with tempfile.TemporaryDirectory() as tmp:
        args = ["--project", str(root.resolve())]
        if sdk:
            args += ["--sdk", str(sdk)]
        if part:
            plan = Path(tmp) / "part.json"
            plan.write_text(json.dumps({"soc_part_number": part}), "utf8")
            args += ["--manifest", str(plan)]
        if device:
            args += ["--device", device]
        if core or board_core:
            args += ["--core", core or board_core]
        _, text, _ = run(SVD, args)
    result = {"role": t.role, **parse(text)}
    if sdk is None:
        result["hint"] = "No SDK attached. Searched the project only. Run attach-sdk first"
    elif result.get("svd_status") == "not_found" and not (sdk / "mcuxsdk/svd").is_dir():
        result["hint"] = (
            "The SDK has no mcuxsdk/svd folder. Fetch the mcux-soc-svd west project into the "
            "SDK workspace with the user's approval, or copy the SVD file into svd/ in the project"
        )
    return result
