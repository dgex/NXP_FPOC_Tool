"""Board profile: what the board itself already uses, extracted - not remembered.

Sources (each fact keeps its `source`):
  * SDK board files: board.h defines, the Config Tools YAML of project_template /
    hello_world pin_mux.c (debug console pins, LEDs, buttons, ...).
  * board_overrides.json in the workspace, written by the FAE from the schematic:
    connector/header map, on-board devices, IO voltage, extra reserved pins,
    jumpers / solder bridges. This is the only place hand-entered facts live, and
    each entry must cite the schematic page or user-guide section.
"""

import re
from pathlib import Path

from .common import art_dir, kv, die, load_json, save_json, now, read_text, workspace
from .pinmux_parse import parse_yaml_blocks, flatten, parse_c_fallback
from . import sdk_index

PROFILE = "board_profile.json"
_DEF_RE = re.compile(r"^\s*#define\s+(BOARD_\w+)\s+(.+?)\s*(?:/[*/].*)?$")

GROUP_RULES = [  # (regex on function name, category, severity)
    (r"DEBUG_?UART|CONSOLE", "debug_console", "ERROR"),
    (r"SWD|JTAG|DEBUG", "debug", "ERROR"),
    (r"LED", "led", "WARN"),
    (r"BUTTON|SW\d|SWITCH", "button", "WARN"),
    (r".", "board_function", "WARN"),
]


def _first(paths):
    for p in paths:
        if p and Path(p).is_file():
            return Path(p)
    return None


def _board_files(idx, board):
    b = idx["boards"][board]
    broot = Path(b["dir"])
    hello = next((Path(d) for e in b["examples"] if e["name"] == "hello_world"
                  for d in e["dirs"] if d and (Path(d) / "pin_mux.c").is_file()), None)
    pin = _first([broot / "project_template" / "pin_mux.c", broot / "pin_mux.c",
                  hello / "pin_mux.c" if hello else None])
    bh = _first([broot / "project_template" / "board.h", broot / "board.h",
                 hello / "board.h" if hello else None])
    if bh is None and hello:
        bh = _first([Path(d) / "board.h" for e in b["examples"] if e["name"] == "hello_world" for d in e["dirs"] if d])
    return pin, bh


def extract(idx, board):
    pin_file, bh_file = _board_files(idx, board)
    prof = {"board": board, "built": now(), "sdk": idx["sdk"], "sdk_version": idx["version"],
            "processor": None, "package": None, "defines": {}, "groups": {},
            "reserved": [], "headers": {}, "onboard_devices": [], "io_voltage_v": None,
            "sources": {"pin_mux": str(pin_file) if pin_file else None,
                        "board_h": str(bh_file) if bh_file else None}}
    if bh_file:
        for line in read_text(bh_file).splitlines():
            m = _DEF_RE.match(line)
            if m and len(prof["defines"]) < 150:
                prof["defines"][m.group(1)] = m.group(2)
    dbg_inst = prof["defines"].get("BOARD_DEBUG_UART_INSTANCE", "").strip("()U ")
    if pin_file:
        src = read_text(pin_file)
        gi, funcs = parse_yaml_blocks(src)
        prof["processor"], prof["package"] = gi.get("processor"), gi.get("package_id")
        pins = flatten(funcs)
        if not pins:
            pins = [dict(p, function="C_CODE") for p in parse_c_fallback(src) if p.get("peripheral")]
        for p in pins:
            prof["groups"].setdefault(p["function"], []).append(
                {k: p.get(k) for k in ("pin", "pin_num", "peripheral", "signal", "identifier", "direction")})
            cat, sev = "board_function", "WARN"
            per = (p.get("peripheral") or "").upper()
            if dbg_inst and re.search(r"(FLEXCOMM|UART)%s$" % re.escape(dbg_inst), per):
                cat, sev = "debug_console", "ERROR"
            else:
                for rx, c, s in GROUP_RULES:
                    if re.search(rx, p["function"], re.I):
                        cat, sev = c, s
                        break
            prof["reserved"].append({"pin": p["pin"], "category": cat, "severity": sev, "direction": p.get("direction"),
                                     "peripheral": p.get("peripheral"), "signal": p.get("signal"),
                                     "reason": "%s in %s" % (p.get("identifier") or p.get("signal") or "", p["function"]),
                                     "source": "sdk:" + pin_file.name})
    return prof


def merge_overrides(prof, ov):
    if not ov:
        return prof
    for r in ov.get("reserved", []):
        if not r.get("pin") or r["pin"].startswith("<"):
            continue
        r = dict(r)
        r.setdefault("severity", "ERROR")
        r.setdefault("category", "override")
        r.setdefault("source", "override")
        prof["reserved"].append(r)
    hdr = {c: {n: m for n, m in (pins or {}).items() if not str(m).startswith("<")}
           for c, pins in (ov.get("headers") or {}).items() if not c.startswith("_")}
    ov = dict(ov, headers={c: p for c, p in hdr.items() if p})
    ov["onboard_devices"] = [d for d in ov.get("onboard_devices", []) if not str(d.get("name", "<")).startswith("<")]
    for k in ("headers", "onboard_devices", "io_voltage_v", "vref_v", "max_pin_current_ma",
              "jumpers", "notes", "flash"):
        v = ov.get(k)
        if v not in (None, "", [], {}) and not (isinstance(v, str) and v.startswith("<")):
            prof[k] = v
    prof["sources"]["overrides"] = "board_overrides.json"
    return prof


def cmd_extract(args):
    idx = sdk_index.load_index()
    brief = load_json(workspace() / "brief.json", {}) or {}
    want = args.board or brief.get("sdk_board") or brief.get("board")
    board = sdk_index.match_board(want, list(idx["boards"])) if want else next(iter(idx["boards"]))
    if not board:
        die("board %s not in SDK index (indexed: %s)" % (want, ",".join(idx["boards"])))
    prof = extract(idx, board)
    ov = load_json(workspace() / "board_overrides.json")
    prof = merge_overrides(prof, ov)
    save_json(art_dir() / PROFILE, prof)
    cats = {}
    for r in prof["reserved"]:
        cats[r["category"]] = cats.get(r["category"], 0) + 1
    kv(board_profile="ok", board=board, processor=prof["processor"], package=prof["package"],
       debug_uart=prof["defines"].get("BOARD_DEBUG_UART_BASEADDR", "?"),
       reserved=",".join("%s:%d" % kv_ for kv_ in sorted(cats.items())) or "none",
       headers="yes" if prof["headers"] else "MISSING (add from schematic in board_overrides.json)",
       io_voltage=prof.get("io_voltage_v") or "unknown", file=art_dir() / PROFILE)
    if prof.get("package") and brief.get("soc") and not str(brief["soc"]).upper().startswith(str(prof["package"]).upper()[:8]):
        print("WARN[SOC_MISMATCH] brief soc %s vs SDK board package %s - confirm the part on the board" % (brief.get("soc"), prof["package"]))
    return 0
