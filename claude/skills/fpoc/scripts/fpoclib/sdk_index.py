"""SDK scout: index the MCUXpresso SDK once, then answer questions in a few lines.

Listing and reading SDK trees is the single biggest token sink in agent-driven
embedded work. This module walks the SDK ONCE (structure + a few header lines,
never whole files) and stores ./fpoc/sdk_index.json. Afterwards every question
("closest example for LPUART + DMA on this board?", "is fsl_lpadc available?",
"which SDK example already muxes P0_24 to LPI2C?") is a lookup that prints <10 lines.

Handles both SDK layouts:
  * classic MCUXpresso SDK 2.x:  boards/<board>/<category>/<example>/{armgcc,pin_mux.c,...}
  * west-based MCUXpresso SDK (24.x+): examples/<category>/<example>/ + examples/_boards/<board>/...
"""

import difflib
import os
import re
from pathlib import Path

from .common import art_dir, kv, die, load_json, save_json, now, read_text, workspace
from .pinmux_parse import parse_yaml_blocks, flatten

INDEX = "sdk_index.json"
_INC_RE = re.compile(r'#include\s+[<"](fsl_[a-z0-9_]+)\.h[>"]')
SKIP_DIRS = {"armgcc", "iar", "mdk", "mcux", "cm33_core1", "build", ".git", "doc", "docs"}


def detect(sdk):
    root = Path(sdk)
    for base in (root / "mcuxsdk", root):
        if (base / "examples" / "_boards").is_dir():
            return "mcuxsdk", base
    if (root / "boards").is_dir():
        return "classic", root
    return "unknown", root


def sdk_version(root, flavor):
    for f in sorted(root.glob("*_manifest_v3_*.xml")):
        m = re.search(r'<ksdk[^>]*version="([^"]+)"', read_text(f, 20000))
        if m:
            return m.group(1)
    for cand in ("SW-Content-Register.txt", "VERSION", "version.txt"):
        t = read_text(root / cand, 4000)
        m = re.search(r"(\d{2}\.\d{2}\.\d{2}|\d+\.\d+\.\d+)", t)
        if m:
            return m.group(1)
    return "unknown"


def norm_board(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def match_board(name, boards):
    """'FRDM-MCXN947' -> 'frdmmcxn947'; 'MIMXRT1060-EVKC' -> 'evkcmimxrt1060'."""
    if not name:
        return None
    n = norm_board(name)
    nb = {norm_board(b): b for b in boards}
    if n in nb:
        return nb[n]
    m = re.match(r"^(mimxrt\w+?)(evk[a-z]?)$", n)
    if m and (m.group(2) + m.group(1)) in nb:
        return nb[m.group(2) + m.group(1)]
    close = difflib.get_close_matches(n, list(nb), n=1, cutoff=0.75)
    return nb[close[0]] if close else None


def _summary(text):
    lines = [l.strip() for l in text.splitlines()]
    out, grab = [], False
    for l in lines:
        if not l:
            if out:
                break
            continue
        if l.startswith("#") or l.startswith("==") or l.startswith("--"):
            grab = grab or "overview" in l.lower()
            if out:
                break
            continue
        if re.match(r"^(overview)\b", l, re.I):
            grab = True
            continue
        out.append(re.sub(r"[*`]", "", l))
        if len(" ".join(out)) > 220:
            break
    return " ".join(out)[:220]


def _drivers_in(dirs):
    found = set()
    for d in dirs:
        if not d or not d.is_dir():
            continue
        for f in d.iterdir():
            if f.suffix in (".c", ".h") and f.is_file():
                found.update(_INC_RE.findall(read_text(f, 200000)))
    return sorted(found)


def _project_name(dirs, fallback):
    for d in dirs:
        for cm in ((d / "armgcc" / "CMakeLists.txt") if d else None, (d / "CMakeLists.txt") if d else None):
            if cm and cm.is_file():
                m = re.search(r"^\s*project\s*\(\s*(\w+)", read_text(cm, 20000), re.M | re.I)
                if m and m.group(1) not in ("${MCUX_SDK_PROJECT_NAME}",):
                    return m.group(1)
    return fallback


def _example_entry(name, rel, dirs, board_dir_for_pins):
    name = _project_name([d for d in dirs if d], name if "/" not in rel else rel.replace("/", "_").replace("\\", "_"))
    srcs = []
    for d in dirs:
        if d and d.is_dir():
            srcs += sorted(f.name for f in d.iterdir() if f.suffix == ".c")
    readme = ""
    for d in dirs:
        for r in ("readme.md", "readme.txt", "example_board_readme.md", "README.md"):
            if d and (d / r).is_file():
                readme = _summary(read_text(d / r, 8000))
                break
        if readme:
            break
    drivers = _drivers_in(dirs)
    pin_file = board_dir_for_pins / "pin_mux.c" if board_dir_for_pins else None
    return {"name": name, "rel": rel, "dirs": [str(d) for d in dirs if d],
            "sources": sorted(set(srcs)), "drivers": drivers, "summary": readme,
            "pin_mux": str(pin_file) if pin_file and pin_file.is_file() else None}


def _walk_examples(board_root, is_example):
    out = []
    for dirpath, dirnames, filenames in os.walk(board_root):
        p = Path(dirpath)
        depth = len(p.relative_to(board_root).parts)
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and depth < 5]
        if depth and is_example(p, dirnames, filenames):
            out.append(p)
    return out


def build(sdk, board_filter=None):
    flavor, base = detect(sdk)
    if flavor == "unknown":
        die("not an MCUXpresso SDK folder: %s (no boards/ or examples/_boards/)" % sdk)
    idx = {"sdk": str(Path(sdk).resolve()), "flavor": flavor, "base": str(base),
           "version": sdk_version(base, flavor), "built": now(), "boards": {},
           "drivers": [], "devices": {}, "proven_mux": {}}
    boards_root = base / ("boards" if flavor == "classic" else "examples/_boards")
    all_boards = sorted(d.name for d in boards_root.iterdir() if d.is_dir())
    idx["all_boards"] = all_boards
    wanted = all_boards
    if board_filter:
        b = match_board(board_filter, all_boards)
        if not b:
            die("board %s not in SDK; boards: %s" % (board_filter, ",".join(all_boards[:30])))
        wanted = [b]
    for b in wanted:
        broot = boards_root / b
        exs = []
        if flavor == "classic":
            dirs = _walk_examples(broot, lambda p, dn, fn: "armgcc" in os.listdir(p)
                                  or (any(f.endswith(".c") for f in fn) and any(f.lower().startswith("readme") for f in fn)))
            for d in dirs:
                if d.name == "project_template":
                    continue
                rel = str(d.relative_to(broot))
                exs.append(_example_entry(d.name, rel, [d], d))
        else:
            dirs = _walk_examples(broot, lambda p, dn, fn: any(
                f in fn for f in ("pin_mux.c", "hardware_init.c", "app.h", "example_board_readme.md")))
            for d in dirs:
                if d.name == "project_template":
                    continue
                rel = str(d.relative_to(broot))
                generic = base / "examples" / rel
                exs.append(_example_entry(d.name, rel, [generic if generic.is_dir() else None, d], d))
        proven = {}
        for e in exs:
            if not e["pin_mux"]:
                continue
            _, funcs = parse_yaml_blocks(read_text(e["pin_mux"]))
            for p in flatten(funcs):
                if p.get("pin") and p.get("peripheral"):
                    key = "%s|%s|%s" % (p["pin"], p["peripheral"], p.get("signal", ""))
                    lst = proven.setdefault(key, [])
                    if e["name"] not in lst and len(lst) < 4:
                        lst.append(e["name"])
        idx["boards"][b] = {"dir": str(broot), "examples": exs}
        idx["proven_mux"][b] = proven
    drivers = set()
    for pat in ("devices/**/drivers/fsl_*.h", "drivers/**/fsl_*.h"):
        drivers.update(p.stem for p in base.glob(pat))
    idx["drivers"] = sorted(drivers)
    for st in list(base.glob("devices/**/startup_*.[Sc]"))[:400]:
        dev = st.parent.parent.name if st.parent.name in ("gcc", "armgcc") else st.parent.name
        lds = sorted(str(p.name) for p in st.parent.glob("*.ld"))
        idx["devices"].setdefault(dev, {"startup": str(st), "linker": lds})
    return idx


def load_index(required=True):
    idx = load_json(art_dir() / INDEX)
    if idx is None and required:
        die("no SDK index: run `fpoc.py sdk index` first")
    return idx


def _brief_board():
    b = load_json(workspace() / "brief.json", {}) or {}
    return b.get("sdk_board") or b.get("board"), b.get("sdk_path")


def cmd_index(args):
    board, sdk = _brief_board()
    sdk = args.sdk or sdk
    if not sdk or sdk.startswith("<"):
        die("give --sdk or set sdk_path in brief.json")
    idx = build(sdk, None if args.all_boards else (args.board or board))
    save_json(art_dir() / INDEX, idx)
    n = sum(len(v["examples"]) for v in idx["boards"].values())
    kv(sdk_index="ok", flavor=idx["flavor"], version=idx["version"],
       boards=",".join(idx["boards"]), examples=n, drivers=len(idx["drivers"]),
       devices=",".join(sorted(idx["devices"])[:8]), file=art_dir() / INDEX)
    return 0


def _pick_board(idx, want):
    if want:
        b = match_board(want, list(idx["boards"]))
        if b:
            return b
    return next(iter(idx["boards"]))


def cmd_find(args):
    idx = load_index()
    board = _pick_board(idx, args.board or _brief_board()[0])
    toks = [t for t in re.split(r"[\s,+/]+", args.query.lower()) if t]
    scored = []
    for e in idx["boards"][board]["examples"]:
        name, drv, summ = e["name"].lower(), " ".join(e["drivers"]).lower(), e["summary"].lower()
        rel = e["rel"].lower()
        s = sum(3 * (t in name) + 2 * (t in drv) + 1 * (t in rel) + 1 * (t in summ) for t in toks)
        if s:
            scored.append((s, -len(e["drivers"]), e))
    scored.sort(key=lambda x: (-x[0], -x[1]))
    kv(board=board, hits=len(scored))
    for s, _, e in scored[:args.n]:
        drv = ",".join(d[4:] for d in e["drivers"] if d not in ("fsl_common", "fsl_debug_console", "fsl_device_registers"))
        print("%2d %-34s %s | %s | %s" % (s, e["name"], e["rel"], drv[:60], e["summary"][:90]))
    return 0 if scored else 1


def cmd_show(args):
    idx = load_index()
    board = _pick_board(idx, args.board or _brief_board()[0])
    for e in idx["boards"][board]["examples"]:
        if e["name"] == args.example or e["rel"] == args.example:
            kv(name=e["name"], rel=e["rel"], dirs=";".join(e["dirs"]), sources=e["sources"],
               drivers=e["drivers"], pin_mux=e["pin_mux"] or "-")
            print("SUMMARY: " + e["summary"])
            if e["pin_mux"]:
                _, funcs = parse_yaml_blocks(read_text(e["pin_mux"]))
                for p in flatten(funcs):
                    print("PIN %s %s/%s (%s)" % (p["pin"], p.get("peripheral"), p.get("signal"), p["function"]))
            return 0
    die("example %s not found on %s" % (args.example, board), 1)


def cmd_drivers(args):
    idx = load_index()
    hits = [d for d in idx["drivers"] if not args.filter or args.filter.lower() in d]
    kv(count=len(hits))
    print(" ".join(hits[:80]))
    return 0


def cmd_proven(args):
    """Which SDK examples already use a given pin or peripheral on this board."""
    idx = load_index()
    board = _pick_board(idx, args.board or _brief_board()[0])
    q = args.query.upper()
    n = 0
    for key, exs in sorted(idx["proven_mux"].get(board, {}).items()):
        if q in key.upper():
            print("%s <- %s" % (key, ",".join(exs)))
            n += 1
            if n >= 25:
                break
    kv(matches=n)
    return 0 if n else 1
