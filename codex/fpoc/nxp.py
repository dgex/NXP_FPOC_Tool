"""Local adapter for an individually supplied Board Migrator release."""

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from .catalog import inside

ARCHIVE_SHA = "9383879da4a6c428b508a5074c808ac7a1d1bc5b2238c2da1d549b4efa96379e"
ROOT = "board-migrator-1.0.0/skills/"
CACHE = Path(".fpoc")
SETTINGS = CACHE / "nxp.json"
FILES = ("pin_mux.c", "pin_mux.h", "clock_config.c", "clock_config.h")


def settings():
    cfg = json.loads(SETTINGS.read_text("utf8")) if SETTINGS.is_file() else {}
    for key, env in (("archive", "FPOC_NXP_ZIP"), ("tools", "MCUX_CONFIG_TOOLS_PATH")):
        if os.getenv(env):
            cfg[key] = os.environ[env]
    return cfg


def verified(path):
    blob = Path(path).read_bytes()
    if hashlib.sha256(blob).hexdigest() != ARCHIVE_SHA:
        raise ValueError(
            "Unrecognized Board Migrator archive. Expected the reviewed NXP 1.0.0 release"
        )
    return zipfile.ZipFile(io.BytesIO(blob))


def setup(archive, tools):
    cfg = settings()
    if archive:
        cfg["archive"] = str(archive.resolve())
    if tools:
        cfg["tools"] = str(tools.resolve())
    if not cfg.get("archive"):
        raise ValueError("Supply --archive PATH to the NXP Board-Migrator-1.0.0.zip")
    with verified(cfg["archive"]) as z:
        counts = {
            kind: sum(f"/data/{kind}/" in n and n.endswith(".json") for n in z.namelist())
            for kind in ("devices", "configagent_boards")
        }
    CACHE.mkdir(exist_ok=True)
    if archive or tools:
        SETTINGS.write_text(json.dumps(cfg, indent=2), "utf8")
    return {**counts, **invoke("doctor", {})}


def invoke(action, payload):
    cfg = settings()
    if "archive" not in cfg:
        raise ValueError("Configure the local NXP archive using fpoc nxp --archive PATH")
    with verified(cfg["archive"]) as z, tempfile.TemporaryDirectory() as tmp:
        scripts = ROOT + "pin-clock-config/scripts/"
        tables = ROOT + "board-migrator/scripts/inputs_"
        selected = {scripts + "config_tools.py"}
        if action == "documents":
            selected.update(n for n in z.namelist() if n.startswith(tables) and n.endswith(".py"))
        elif action == "generate":
            selected.update(
                n for n in z.namelist() if n.startswith(scripts) and not n.endswith("/")
            )
        elif action == "check":
            selected.update(
                scripts + script
                for script in ("pin_data.py", "pin_check.py", "clock_check.py", "mcu_data.py")
            )
            board_file = scripts + "data/configagent_boards/" + payload["board"] + ".json"
            if board_file in z.namelist():
                selected.add(board_file)
                part = json.loads(z.read(board_file))["default_soc"]
                device = scripts + "data/devices/" + part + ".json"
                if device in z.namelist():
                    selected.add(device)
        for name in selected:
            z.extract(name, tmp)
        root = Path(tmp) / ROOT
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(Path(__file__).with_name("_vendor.py").resolve()),
                str(root),
                action,
            ],
            input=json.dumps({**payload, "tools": cfg.get("tools")}),
            text=True,
            encoding="utf8",
            cwd=tmp,
            capture_output=True,
            check=False,
            timeout=360 if action == "generate" else 90,
        )
        if result.returncode:
            raise ValueError(
                "NXP integration failed: " + (result.stderr.strip() or result.stdout.strip())[-400:]
            )
        return json.loads(result.stdout)


def device_pin(board_name, pad):
    """Return one package ball and its multiplexed functions, never the full database."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", board_name) or not re.fullmatch(r"[A-Za-z0-9_]+", pad):
        raise ValueError("Use the board name and a single pad name")
    cfg = settings()
    if not cfg.get("archive"):
        raise ValueError("Configure Board Migrator with fpoc nxp --archive PATH")
    with verified(cfg["archive"]) as z:
        data = ROOT + "pin-clock-config/scripts/data/"
        try:
            part = json.loads(z.read(data + "configagent_boards/" + board_name + ".json"))[
                "default_soc"
            ]
            rows = json.loads(z.read(data + "devices/" + part + ".json"))
        except KeyError as e:
            raise ValueError("Missing board or device in NXP database") from e

    def canonical(value):
        return re.sub(r"^(PIO|PORT)(?=\d)", "P", value.upper())

    matches = [r for r in rows if canonical(r["pin_signal"].split("/")[0]) == canonical(pad)]
    if len(matches) != 1:
        raise ValueError("Pad missing or ambiguous for " + part)
    row = matches[0]
    funcs = row["peripherals"]
    return {
        "part": part,
        "pad": row["pin_signal"].split("/")[0],
        "ball": row["pin_num"],
        "functions": dict(list(funcs.items())[:32]),
        "total": len(funcs),
        "scope": "Database possibilities only. Confirm mux and PCB separately.",
    }


def assembly_id(board, revision):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", board) or not revision.strip():
        raise ValueError("Supply board name and revision")
    return hashlib.sha256(json.dumps([board, revision]).encode()).hexdigest()


def index_docs(board, revision, pdf, netlist, bom):
    key = assembly_id(board, revision)
    inputs = {
        k: str(path.resolve())
        for k, path in (("pdf", pdf), ("netlist", netlist), ("bom", bom))
        if path
    }
    if not inputs:
        raise ValueError("Select at least one of --pdf, --netlist or --bom")
    hashes = {k: hashlib.sha256(Path(v).read_bytes()).hexdigest() for k, v in inputs.items()}
    data = invoke("documents", {"paths": inputs})
    if pdf and not netlist:
        data["warnings"].append("PDF only for routing. Net connectivity unverified")
    CACHE.mkdir(exist_ok=True)
    file = CACHE / (key + ".json")
    file.write_text(json.dumps(dict(paths=inputs, hashes=hashes, **data)), "utf8")
    return {
        "board": board,
        "revision": revision,
        "files": list(inputs),
        "nets": len(data["nets"]),
        "parts": len(data["parts"]),
        "pages": data["pages"],
        "warnings": data["warnings"][:4],
    }


def documents(board, revision):
    file = CACHE / (assembly_id(board, revision) + ".json")
    if not file.is_file():
        raise ValueError("No board documents indexed for this board and revision")
    data = json.loads(file.read_text("utf8"))
    for k, path in data["paths"].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != data["hashes"][k]:
            raise ValueError("Board documents changed. Re-index before using them")
    return data


def lookup(board, revision, term):
    if not 1 <= len(term.strip()) <= 80:
        raise ValueError("Expected a component, pin or net")
    data = documents(board, revision)
    key = term.upper()
    hits = []
    for name, nodes in data["nets"].items():
        if key == name.upper() or any(key in (n.upper(), n.upper().split(".")[0]) for n in nodes):
            hits.append({"net": name, "nodes": nodes[:15], "total": len(nodes)})
    refs = {n.split(".")[0] for h in hits[:5] for n in h["nodes"]}
    refs.add(key)
    leads = {}
    for entries in data["leads"].values():
        for label, item in entries.items():
            if label.upper() == key:
                leads[label] = item["pages"][:12]
    return {
        "board": board,
        "revision": revision,
        "sources": {k: Path(v).name for k, v in data["paths"].items()},
        "nets": hits[:5],
        "net_count": len(hits),
        "bom": {ref: data["parts"][ref] for ref in sorted(refs)[:16] if ref in data["parts"]},
        "pdf_leads_only": leads,
        "warnings": data["warnings"][:3],
    }


def check_console(header, app, init, plan):
    """Check the MCXN947 polling port's FRO12M -> Flexcomm divider chain."""

    def literal(pattern, body):
        found = set(re.findall(pattern, body, re.MULTILINE))
        if len(found) != 1:
            raise ValueError("Unresolved or ambiguous MCXN947 console clock expression")
        return found.pop()

    def code(path):
        return re.sub(r"/\*.*?\*/|//[^\n]*", "", path.read_text("utf8"), flags=re.DOTALL)

    h = code(header)
    a = code(app)
    i = code(init)
    unit = literal(r"^\s*#define\s+DEMO_LPUART\s+LPUART(\d+)\b", a)
    attach = literal(r"^\s*#define\s+BOARD_DEBUG_UART_CLK_ATTACH\s+kFRO12M_to_FLEXCOMM(\d+)\b", h)
    getter = literal(
        r"^\s*#define\s+DEMO_LPUART_CLK_FREQ\s+CLOCK_GetLPFlexCommClkFreq\((\d+)[uU]?\)", a
    )
    debug = literal(r"^\s*#define\s+BOARD_DEBUG_UART_INSTANCE\s+(\d+)[uU]?\b", h)
    declared = int(literal(r"^\s*#define\s+BOARD_DEBUG_UART_CLK_FREQ\s+(\d+)[uU]?\b", h))
    divider = int(
        literal(r"CLOCK_SetClkDiv\(\s*kCLOCK_DivFlexcom" + unit + r"Clk,\s*(\d+)[uU]?\s*\)", i)
    )
    if (
        len({unit, attach, getter, debug}) != 1
        or not re.search(r"CLOCK_AttachClk\(\s*BOARD_DEBUG_UART_CLK_ATTACH\s*\)", i)
        or not divider
        or plan.flexcomm_console_hz * divider != 12000000
        or declared != plan.flexcomm_console_hz
        or not any(
            c.id.removesuffix(".outFreq") == "FRO_12M_clock" and c.hz == 12000000
            for c in plan.clocks
        )
        or not any(r.ip == "LP_FLEXCOMM" + unit for r in plan.routes.values())
    ):
        raise ValueError("FRO12M / divider, console frequency, route or Flexcomm instance mismatch")
    return {
        "instance": "LPUART" + unit,
        "source": "FRO12M",
        "divider": divider,
        "declared_hz": declared,
    }


def inspect(sdk, t, info, pins):
    from .board import port_file, resource_key

    plan = t.nxp
    if not settings().get("archive"):
        if plan:
            raise ValueError("This plan requires fpoc nxp --archive PATH")
        return None
    if not info.get("board_name"):
        raise ValueError("Cannot bind NXP database to unknown board.h")
    clock = port_file(sdk, t, "clock_config.c")
    if not clock:
        candidate = inside(
            sdk, f"examples/_boards/{t.board.split('@')[0]}/common/clock/clock_config.c"
        )
        if candidate.is_file():
            clock = candidate
    init = port_file(sdk, t, "hardware_init.c")
    payload = {
        "board": info["board_name"],
        "package": info.get("package_id"),
        "pin_file": str(pins) if pins else None,
        "clock_dir": str(clock.parent) if clock else None,
        "init": str(init) if init else None,
        "plan": plan.model_dump() if plan else {},
        "pads": list(t.seed_pins) or info.get("pin_sample", []),
    }
    result = invoke("check", payload)
    if plan and plan.clocks:
        for c in plan.clocks:
            expected = t.board.partition("@")[2]
            if (
                c.core
                and expected in ("cm7", "cm4")
                and c.id.removesuffix(".outFreq") != expected[1:].upper() + "_CLK_ROOT"
            ):
                result["errors"].append(f"{c.id} does not identify {expected} root")
    if plan and len({resource_key(k, t.board) for k in plan.routes}) != len(plan.routes):
        result["errors"].append("Duplicate route aliases for the same physical pin")
    if plan and plan.flexcomm_console_hz:
        app = port_file(sdk, t, "app.h")
        if t.board != "frdmmcxn947@cm33_core0" or not app or not init:
            raise ValueError("Static Flexcomm console check needs the FRDM-MCXN947 core 0 port")
        result["console_clock"] = check_console(
            inside(sdk, "examples/_boards/frdmmcxn947/board.h"), app, init, plan
        )
    if clock:
        result["clock_source"] = clock.relative_to(sdk).as_posix()
    if plan:
        for pad, route in plan.routes.items():
            if resource_key(pad, t.board) not in {resource_key(k, t.board) for k in t.seed_pins}:
                result["errors"].append(f"{pad} needs an explicit seed_pins setting")
            if not route.endpoint:
                continue
            if not t.revision or not plan.mcu_ref:
                raise ValueError("An endpoint requires target revision and nxp.mcu_ref")
            docs = documents(info["board_name"], t.revision)
            if not docs["nets"]:
                raise ValueError(
                    "An endpoint requires a netlist. PDF text cannot prove connectivity"
                )
            ball = result["balls"].get(pad)
            if not ball:
                continue
            node = plan.mcu_ref + "." + ball
            nets = [
                (name, nodes)
                for name, nodes in docs["nets"].items()
                if node in nodes or route.endpoint in nodes
            ]
            if (
                len(nets) != 1
                or not {node, route.endpoint}.issubset(nets[0][1])
                or node == route.endpoint
            ):
                result["errors"].append(
                    f"{node} and {route.endpoint} are not confirmed on one unique direct net"
                )
                continue
            name, nodes = nets[0]
            result.setdefault("connections", []).append([node, name, route.endpoint])
            if len(nodes) > 2:
                result["warnings"].append(
                    f"{name} shared with {len(nodes) - 2} more nodes. Check loading and other drivers"
                )
            for ref in (plan.mcu_ref, route.endpoint.split(".")[0]):
                part = docs["parts"].get(ref)
                if not part:
                    result["warnings"].append(f"{ref} population unknown")
                elif not part["populated"]:
                    result["errors"].append(f"{ref} marked unpopulated")
    return result


def generate(root, brief, role):
    from .board import check_board, pin_settings, resource_key

    t = next((t for t in brief.targets if t.role == role), None)
    if not t or not t.nxp or not t.nxp.routes or not t.nxp.clocks:
        raise ValueError("Generation requires an explicit role, pin routes and clock targets")
    check = check_board(brief)
    if check["blocked"]:
        raise ValueError("Run fpoc check and resolve conflicts first")
    item = next(a for a in check["targets"] if a["role"] == role)
    dest = inside(root, f"generated/{role}")
    if dest.exists():
        raise ValueError("Review or move the existing candidate first")
    dest.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent.resolve()) as tmp:
        stage = Path(tmp) / "candidate"
        result = invoke(
            "generate",
            {
                "board": item["board_name"],
                "package": item["package_id"],
                "plan": t.nxp.model_dump(),
                "out": str(stage),
            },
        )
        if not result.get("ok"):
            if result.get("hint"):
                raise ValueError(f"{result['hint']} {result.get('errors', [])[:1]}"[:550])
            raise ValueError(str(result)[:550])
        core = t.board.partition("@")[2]
        if core and result.get("core") != core:
            raise ValueError(f"Generator core {result.get('core')} differs from {core}")
        if any(not (stage / f).is_file() for f in FILES):
            raise ValueError("Config Tools did not emit all four source/header files")
        pin_file = (stage / "pin_mux.c").read_text("utf8")
        expected = {resource_key(p, t.board): v.upper() for p, v in t.seed_pins.items()}
        calls = list(pin_settings(pin_file))
        for pad in t.nxp.routes:
            k = resource_key(pad, t.board)
            values = {v for p, v, _ in calls if p == k}
            if values != {expected[k]}:
                raise ValueError(
                    f"Config Tools emitted unexpected mux setting for {pad}: {sorted(values)}"
                )
        stage.rename(dest)
    return {"candidate": str(dest), "linked": False, **result}
