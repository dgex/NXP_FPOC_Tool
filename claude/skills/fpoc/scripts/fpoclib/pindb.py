"""Pin legality database: which signal can sit on which pin, for one part.

FPOC Forge ships NO pin data of its own (no hand-typed tables = no invented
facts). It loads, in this order:
  1. --pindb DIR / env FPOC_PINDB_DIR / state config `pindb_dir`
     (folder of <PART>.json in the Board Migrator device format:
      [{"pin_num": "A1", "pin_signal": "PIO1_8/FC4_P0/...", "peripherals": {"LP_FLEXCOMM4": "LPFLEXCOMM_P0"}}])
  2. an installed Board Migrator `pin-clock-config` skill (same format, full coverage)
  3. i.MX RT only: the SDK's fsl_iomuxc.h (every legal pin/function macro, full coverage)
  4. last resort: muxes seen in the SDK's own example pin_mux.c files (PARTIAL coverage:
     a pin missing from it is "unknown", never "illegal")
"""

import difflib
import glob
import json
import os
import re
from pathlib import Path

from .common import load_json
from .pinmux_parse import split_rt_macro

BM_CANDIDATES = [
    "~/.claude/skills/pin-clock-config/scripts/data/devices",
    "~/.copilot/skills/pin-clock-config/scripts/data/devices",
    "~/.agents/skills/pin-clock-config/scripts/data/devices",
    ".claude/skills/pin-clock-config/scripts/data/devices",
    ".github/skills/pin-clock-config/scripts/data/devices",
]

_ALIAS = re.compile(r"^(P|PIO)(\d+)_(\d+)$", re.I)


def canon(name):
    """Comparable key: PIO1_8 / P1_8 / p1_08 -> P1_8 ; others upper-cased."""
    n = (name or "").strip().upper()
    m = _ALIAS.match(n)
    if m:
        return "P%d_%d" % (int(m.group(2)), int(m.group(3)))
    return n


def norm_sig(s):
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def sig_match(peripheral, actual, wanted):
    """Strict signal comparison ('D1' must never match 'D, 16')."""
    ns, nw, np_ = norm_sig(actual), norm_sig(wanted), norm_sig(peripheral)
    if not nw or ns == nw or nw == np_ + ns:
        return True
    if nw == "GPIO" and ns.startswith("GPIO"):
        return True
    if (len(nw) >= 2 and nw[0].isalpha() and ns.endswith(nw)
            and not ns[:-len(nw)][-1:].isdigit()):
        return True                       # 'LPFLEXCOMM_P0' vs 'P0'
    return False


class PinDB:
    def __init__(self, part, source, coverage, pins):
        self.part, self.source, self.coverage = part, source, coverage
        self.pins = pins                     # canon name -> entry
        self.by_ball = {}
        for k, e in pins.items():
            if e.get("pin_num"):
                self.by_ball[str(e["pin_num"]).upper()] = k

    # ---- lookups -------------------------------------------------------
    def find(self, name):
        c = canon(name)
        if c in self.pins:
            return c
        if c in self.by_ball:
            return self.by_ball[c]
        for k, e in self.pins.items():          # an alternate segment name
            if c in (canon(s) for s in e.get("segments", [])[1:2]):
                return k
        return None

    def suggest(self, name, n=4):
        return difflib.get_close_matches(canon(name), list(self.pins), n=n, cutoff=0.6)

    def signal_on_pin(self, pin_key, peripheral, signal=None):
        """-> (ok, actual_signal_text or None)"""
        per = self.pins[pin_key]["peripherals"]
        want_p = norm_sig(peripheral)
        for p, s in per.items():
            if norm_sig(p) == want_p:
                if not signal:
                    return True, s
                return sig_match(p, s, signal), s
        return False, None

    def carriers(self, peripheral, signal=None, limit=8):
        out = []
        for k, e in sorted(self.pins.items()):
            ok, s = self.signal_on_pin(k, peripheral, signal)
            if ok:
                out.append("%s(%s)" % (e.get("name", k), s))
        return out[:limit]

    def is_supply(self, pin_key):
        return "SUPPLY" in self.pins[pin_key]["peripherals"]

    def special_roles(self, pin_key):
        """Reserved-type roles a pin can carry: debug, boot strap, crystal, boot flash."""
        roles = []
        for p, s in self.pins[pin_key]["peripherals"].items():
            up, us = p.upper(), s.upper()
            if up == "SWD" and ("SWCLK" in us or "SWDIO" in us):
                roles.append(("debug", "ERROR", "%s %s" % (p, s)))
            elif up == "JTAG" and any(t in us for t in ("TMS", "TCK", "TCLK")):
                roles.append(("debug", "ERROR", "%s %s (SWD on Arm)" % (p, s)))
            elif (up in ("SWD", "JTAG") and any(t in us for t in ("SWO", "TDO", "TDI"))) or "SWO" in us:
                roles.append(("debug_aux", "WARN", "%s %s" % (p, s)))
            elif up in ("SWD", "JTAG", "TPIU") or "TRACE" in us:
                roles.append(("debug_aux", "INFO", "%s %s" % (p, s)))
            elif "BOOT_MODE" in us:
                roles.append(("boot_strap", "ERROR", "%s %s" % (p, s)))
            elif "BOOT_CFG" in us or "BT_CFG" in us or "ISPMODE" in us:
                roles.append(("boot_strap", "WARN", "%s %s" % (p, s)))
            elif re.search(r"(^|_)E?XTAL|XTALI|XTALO", us):
                roles.append(("crystal", "WARN", "%s %s" % (p, s)))
            elif re.match(r"^FLEXSPI1?$", up) and "_A_" in us:
                roles.append(("boot_flash", "WARN", "%s %s" % (p, s)))
        return roles


def _from_device_list(part, data, source):
    pins = {}
    for e in data:
        segs = [s.strip() for s in e.get("pin_signal", "").split("/") if s.strip()]
        if not segs:
            continue
        pins[canon(segs[0])] = {"name": segs[0], "pin_num": e.get("pin_num"),
                                "segments": segs, "peripherals": e.get("peripherals", {})}
    return PinDB(part, source, "full", pins)


def _resolve_part_file(d, part):
    d = Path(d)
    exact = d / (part + ".json")
    if exact.exists():
        return exact
    names = sorted(p for p in d.glob("*.json"))
    for p in names:
        if p.stem.upper().startswith(part.upper()):
            return p
    for p in names:
        if part.upper().startswith(p.stem.upper()):
            return p
    return None


def _iomuxc_db(part, sdk):
    hits = []
    for pat in ("devices/%s*/drivers/fsl_iomuxc.h", "**/devices/**/%s*/drivers/fsl_iomuxc.h"):
        hits = glob.glob(os.path.join(sdk, pat % part[:10]), recursive=True)
        if hits:
            break
    if not hits:
        return None
    pins = {}
    with open(hits[0], encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()
    for line in lines:
        m = re.match(r"#define\s+IOMUXC_(GPIO_\w+)\s+0x", line)
        if not m:
            continue
        parts = split_rt_macro(m.group(1))
        if not parts:
            continue
        pin, per, sig = parts
        e = pins.setdefault(canon(pin), {"name": pin, "pin_num": None, "segments": [pin], "peripherals": {}})
        e["peripherals"][per] = sig
    return PinDB(part, "sdk:" + hits[0], "full", pins) if pins else None


def _proven_db(part, sdk_index, board):
    pins = {}
    proven = (sdk_index or {}).get("proven_mux", {}).get(board, {})
    for key in proven:
        pin, per, sig = key.split("|")
        e = pins.setdefault(canon(pin), {"name": pin, "pin_num": None, "segments": [pin], "peripherals": {}})
        e["peripherals"][per] = sig
    return PinDB(part, "sdk-examples(partial)", "partial", pins) if pins else None


def load(part, sdk=None, sdk_index=None, board=None, explicit=None, workspace=None):
    """Return (PinDB or None, note)."""
    cands = []
    if explicit:
        cands.append(explicit)
    if os.environ.get("FPOC_PINDB_DIR"):
        cands.append(os.environ["FPOC_PINDB_DIR"])
    for c in BM_CANDIDATES:
        p = (Path(workspace or os.getcwd()) / c) if c.startswith(".") else Path(c).expanduser()
        cands.append(str(p))
    for d in cands:
        if d and Path(d).is_dir():
            f = _resolve_part_file(d, part)
            if f:
                data = load_json(f)
                if isinstance(data, list):
                    return _from_device_list(f.stem, data, "pindb:" + str(f)), "ok"
    if sdk and re.match(r"^MIMXRT1", part or "", re.I):
        db = _iomuxc_db(part, sdk)
        if db:
            return db, "ok"
    db = _proven_db(part, sdk_index, board)
    if db:
        return db, "partial: only muxes used by SDK examples are known"
    return None, "no pin data for %s (install Board Migrator or set FPOC_PINDB_DIR)" % part
