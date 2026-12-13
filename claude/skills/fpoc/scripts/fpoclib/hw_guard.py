"""HW guard: deterministic checks that stop hardware mistakes before code exists.

`hw check` reads hw_plan.json + fpoc/board_profile.json + a pin database and
reports ERROR / WARN / INFO findings with stable codes. ERRORs block the HW gate
unless waived in hw_plan.json with a written reason (waivers stay visible in
the report and in the customer package).

`hw verify-pinmux` closes the loop after pin_mux.c exists (from Config Tools,
the Board Migrator generator, or an SDK example): every planned pin must be
there with the planned function, inputs must have their input buffer enabled.
"""

import re
from pathlib import Path

from .common import art_dir, kv, die, load_json, read_text, workspace, Findings, now
from . import pindb as pdb
from . import sdk_index, state
from .pinmux_parse import parse_yaml_blocks, flatten, parse_c_fallback

REPORT = "hw_report.md"
INPUT_DIRS = ("in", "input", "bidir", "inout")


def _waived(f, waivers):
    for w in waivers:
        if w.get("code") == f["code"] and (not w.get("pin") or pdb.canon(w["pin"]) == pdb.canon(f.get("pin", ""))):
            reason = (w.get("reason") or "").strip()
            if reason and not reason.startswith("<"):
                return reason
    return None


def _mode_of(s):
    t = ("%s %s %s" % (s.get("mode", ""), s.get("function", ""), s.get("signal", ""))).lower()
    for m in ("uart", "spi", "i2c"):
        if m in t:
            return m
    return None


def check(plan, prof, db, idx, board):
    F = Findings()
    sigs = plan.get("signals", [])
    proven = (idx or {}).get("proven_mux", {}).get(board, {}) if idx else {}
    proven_c = {}
    for key, exs in proven.items():
        pin, per, sig = key.split("|")
        proven_c.setdefault(pdb.canon(pin), []).append((per, sig, exs))
    io_v = plan.get("io_voltage_v") or prof.get("io_voltage_v")
    vref = prof.get("vref_v") or io_v
    max_ma = prof.get("max_pin_current_ma")
    headers = prof.get("headers") or {}
    header_of = {}
    for conn, pins in headers.items():
        for num, mcu in (pins or {}).items():
            header_of.setdefault(pdb.canon(str(mcu)), []).append("%s-%s" % (conn, num))
    reserved = {}
    for r in prof.get("reserved", []):
        reserved.setdefault(pdb.canon(r["pin"]), []).append(r)

    if db is None:
        F.add("ERROR", "PINDB_UNAVAILABLE", "no pin legality data: pins cannot be verified "
              "(install Board Migrator pin-clock-config or set FPOC_PINDB_DIR)")
    elif db.coverage != "full":
        F.add("WARN", "PINDB_PARTIAL", "only SDK-example muxes known (%s); unknown pins are "
              "UNVERIFIED, not illegal" % db.source)
    if not headers:
        F.add("WARN", "HEADER_MAP_MISSING", "no connector map: routing of pins to headers is not "
              "verified - add `headers` from the schematic to board_overrides.json")

    seen_pin, seen_sig, fc_modes, status = {}, {}, {}, {}
    for s in sigs:
        sid = s.get("id") or "?"
        miss = [k for k in ("id", "pin", "peripheral", "direction") if not s.get(k) or str(s.get(k)).startswith("<")]
        if miss:
            F.add("ERROR", "PLAN_FIELD_MISSING", "missing %s" % ",".join(miss), id=sid)
            continue
        pin, per, sig = s["pin"], s["peripheral"], s.get("signal")
        key = None
        if db:
            key = db.find(pin)
            if key is None:
                lvl = "ERROR" if db.coverage == "full" else "WARN"
                code = "PIN_UNKNOWN" if lvl == "ERROR" else "PIN_UNVERIFIED"
                F.add(lvl, code, "pin %s not in %s; close: %s" % (pin, db.part, ",".join(db.suggest(pin)) or "-"), id=sid, pin=pin)
            elif db.is_supply(key):
                F.add("ERROR", "PIN_IS_SUPPLY", "%s is a supply/ground pin" % pin, id=sid, pin=pin)
            else:
                ok, actual = db.signal_on_pin(key, per, sig)
                if not ok:
                    alts = db.carriers(per, sig)
                    if actual is None:
                        F.add("ERROR" if db.coverage == "full" else "WARN", "SIGNAL_NOT_ON_PIN",
                              "%s cannot carry %s. Pins that can: %s" % (pin, per, ",".join(alts) or "none"), id=sid, pin=pin)
                    else:
                        F.add("ERROR", "SIGNAL_MISMATCH", "%s carries %s/%s, plan says %s. Pins with %s/%s: %s" % (
                            pin, per, actual, sig, per, sig, ",".join(alts) or "none"), id=sid, pin=pin)
                for role, lvl, what in db.special_roles(key):
                    if pdb.norm_sig(what.split()[0]) == pdb.norm_sig(per):
                        continue                       # the plan uses the role on purpose
                    code = {"debug": "RESERVED_DEBUG", "debug_aux": "DEBUG_AUX_PIN",
                            "boot_strap": "RESERVED_BOOT_STRAP", "crystal": "RESERVED_CRYSTAL",
                            "boot_flash": "RESERVED_BOOT_FLASH"}[role]
                    hint = {"RESERVED_DEBUG": "re-muxing it kills SWD debug/flash",
                            "DEBUG_AUX_PIN": "trace/aux debug function",
                            "RESERVED_BOOT_STRAP": "sampled at reset: an external load can change the boot mode",
                            "RESERVED_CRYSTAL": "crystal/oscillator pin: check the board populates no crystal here",
                            "RESERVED_BOOT_FLASH": "can be the boot-flash FlexSPI port: confirm on the schematic"}[code]
                    F.add(lvl, code, "%s also = %s; %s" % (pin, what, hint), id=sid, pin=pin)
        ck = pdb.canon(pin)
        if ck in seen_pin:
            F.add("ERROR", "DUPLICATE_PIN", "%s already used by %s" % (pin, seen_pin[ck]), id=sid, pin=pin)
        seen_pin[ck] = sid
        if sig and not per.upper().startswith("GPIO"):
            sk = (pdb.norm_sig(per), pdb.norm_sig(sig))
            if sk in seen_sig:
                F.add("WARN", "DUPLICATE_SIGNAL", "%s/%s also on %s" % (per, sig, seen_sig[sk]), id=sid, pin=pin)
            seen_sig[sk] = sid
        for r in reserved.get(ck, []):
            rdir = (r.get("direction") or "").lower()
            dir_clash = (rdir.startswith("out") and s.get("direction") in INPUT_DIRS[:2]) or \
                        (rdir.startswith("in") and s.get("direction") == "out")
            same = (r.get("peripheral") and pdb.norm_sig(r["peripheral"]) == pdb.norm_sig(per)
                    and (not sig or not r.get("signal") or pdb.sig_match(per, r["signal"], sig))
                    and not dir_clash)
            if same:
                F.add("INFO", "REUSES_BOARD_FUNCTION", "%s keeps the board's own %s/%s" % (pin, r.get("peripheral"), r.get("signal")), id=sid, pin=pin)
            else:
                F.add(r.get("severity", "WARN"), "RESERVED_" + r.get("category", "board").upper(),
                      "%s is used by the board: %s (%s)" % (pin, r.get("reason", ""), r.get("source", "")), id=sid, pin=pin)
        hits = [e for e in proven_c.get(ck, []) if pdb.norm_sig(e[0]) == pdb.norm_sig(per)]
        if hits:
            F.add("INFO", "PROVEN_IN_SDK", "%s/%s used by SDK example(s) %s" % (per, hits[0][1], ",".join(hits[0][2])), id=sid, pin=pin)
        status[sid] = {"proven": bool(hits), "header": ",".join(header_of.get(ck, [])) or "-"}
        if headers:
            if ck not in header_of:
                F.add("WARN", "NOT_ON_HEADER", "%s not found on any connector in the header map" % pin, id=sid, pin=pin)
            elif s.get("header") and s["header"] not in header_of[ck]:
                F.add("ERROR", "HEADER_MISMATCH", "plan says %s, map says %s" % (s["header"], ",".join(header_of[ck])), id=sid, pin=pin)
        # ---- electrical -------------------------------------------------------
        ev = s.get("ext_voltage_v")
        if ev:
            if not io_v:
                F.add("WARN", "IO_VOLTAGE_UNKNOWN", "external side is %sV but the MCU IO domain voltage is unknown "
                      "(set io_voltage_v from the schematic)" % ev, id=sid, pin=pin)
            elif abs(float(ev) - float(io_v)) > 0.3 and not s.get("level_shifter"):
                F.add("ERROR", "LEVEL_MISMATCH", "external %sV vs MCU IO %sV and no level_shifter" % (ev, io_v), id=sid, pin=pin)
        isi2c = "I2C" in per.upper() or (sig or "").upper() in ("SDA", "SCL") or _mode_of(s) == "i2c"
        if isi2c:
            pu = str(s.get("pullup", "")).lower()
            if not pu or pu.startswith("<"):
                F.add("WARN", "I2C_PULLUP_UNSPECIFIED", "say where the I2C pull-up is (board Rxx / module / external)", id=sid, pin=pin)
            elif "internal" in pu:
                F.add("WARN", "I2C_INTERNAL_PULLUP", "internal pull-ups are weak (tens of kOhm): use external 2.2k-4.7k", id=sid, pin=pin)
        if "CAN" in per.upper() and s.get("mode") != "loopback" and not s.get("transceiver"):
            F.add("ERROR", "CAN_NO_TRANSCEIVER", "CAN pins need a transceiver (name it, or set mode=loopback)", id=sid, pin=pin)
        if s.get("direction") == "analog":
            mx = s.get("max_input_v")
            if mx and vref and float(mx) > float(vref):
                F.add("ERROR", "ADC_OVERVOLTAGE", "input up to %sV > VREF %sV: add a divider" % (mx, vref), id=sid, pin=pin)
            elif not mx:
                F.add("WARN", "ADC_RANGE_UNSPECIFIED", "give max_input_v of the analog source", id=sid, pin=pin)
        cur = s.get("current_ma")
        if cur:
            if max_ma and float(cur) > float(max_ma):
                F.add("ERROR", "PIN_OVERCURRENT", "%smA > pin limit %smA: use a driver/transistor" % (cur, max_ma), id=sid, pin=pin)
            elif not max_ma and float(cur) >= 8:
                F.add("WARN", "PIN_CURRENT_CHECK", "%smA load: check the datasheet drive limit (set max_pin_current_ma)" % cur, id=sid, pin=pin)
        m = re.match(r"^(LP_)?FLEXCOMM(\d+)$", per.upper())
        if m and _mode_of(s):
            fc_modes.setdefault(per.upper(), set()).add(_mode_of(s))
    for fc, modes in fc_modes.items():
        if "spi" in modes and len(modes) > 1:
            F.add("ERROR", "FLEXCOMM_MODE_CONFLICT", "%s used as %s: one FLEXCOMM runs one of SPI/UART/I2C" % (fc, "+".join(sorted(modes))))
        elif modes == {"uart", "i2c"}:
            F.add("WARN", "FLEXCOMM_UART_I2C", "%s as UART+I2C: only valid in the combined LPUART+LPI2C mode - confirm in the RM" % fc)
    # waivers
    for f in F.items:
        if f["level"] in ("ERROR", "WARN"):
            r = _waived(f, plan.get("waivers", []))
            if r:
                f["msg"] = "WAIVED (%s): %s" % (r, f["msg"])
                f["level"] = "INFO"
    return F, status


def _context():
    ws = workspace()
    plan = load_json(ws / "hw_plan.json")
    if plan is None:
        die("hw_plan.json missing (run `fpoc.py init`)")
    prof = load_json(art_dir() / "board_profile.json", {}) or {}
    idx = sdk_index.load_index(required=False)
    brief = load_json(ws / "brief.json", {}) or {}
    part = plan.get("soc") or brief.get("soc") or prof.get("package")
    board = prof.get("board") or (sdk_index.match_board(brief.get("board"), list((idx or {}).get("boards", {}))) if idx else None)
    return ws, plan, prof, idx, brief, part, board


def cmd_check(args):
    ws, plan, prof, idx, brief, part, board = _context()
    if not prof:
        print("WARN[NO_BOARD_PROFILE] run `fpoc.py board extract` first: board-reserved pins are not checked")
    db, note = pdb.load(part or "", sdk=(idx or {}).get("base") or brief.get("sdk_path"),
                        sdk_index=idx, board=board, explicit=args.pindb or state.config_get("pindb_dir"), workspace=ws)
    F, status = check(plan, prof, db, idx, board)
    if not prof:
        F.add("WARN", "NO_BOARD_PROFILE", "board-reserved pins not checked")
    result = "pass" if F.count("ERROR") == 0 else "fail"
    lines = ["# HW check report", "", "- Generated: %s" % now(), "- Board: %s  |  Part: %s" % (board, part),
             "- Pin data: %s (%s)" % (db.source if db else "none", db.coverage if db else note),
             "- Result: **%s** - %d error, %d warning, %d info" % (result.upper(), F.count("ERROR"), F.count("WARN"), F.count("INFO")),
             "", "## Signals", "", "| id | function | pin | peripheral/signal | dir | header | SDK-proven |", "|---|---|---|---|---|---|---|"]
    for s in plan.get("signals", []):
        st = status.get(s.get("id"), {})
        lines.append("| %s | %s | %s | %s/%s | %s | %s | %s |" % (s.get("id"), s.get("function", ""), s.get("pin"), s.get("peripheral"),
                     s.get("signal", ""), s.get("direction", ""), st.get("header", "-"), "yes" if st.get("proven") else "no"))
    lines += ["", "## Findings", "", F.markdown_table(), ""]
    rp = art_dir() / REPORT
    rp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    hashes = state.hw_hashes()
    state.record("hw.check", result=result, errors=F.count("ERROR"), warnings=F.count("WARN"), hashes=hashes)
    kv(hw_check=result, errors=F.count("ERROR"), warnings=F.count("WARN"), info=F.count("INFO"),
       pindb=(db.source if db else "none"), report=rp)
    F.print(args.max)
    return 0 if result == "pass" else 1


def cmd_pininfo(args):
    """Export Board Migrator pin_info.json so its Config Tools generator can make pin_mux.c."""
    import json
    ws, plan, *_ = _context()
    groups = {}
    for s in plan.get("signals", []):
        ip = re.sub(r"\d+$", "", s.get("peripheral", "")) or "GPIO"
        g = groups.setdefault(s.get("peripheral"), {"ip": ip, "pins": [], "signal": [], "description": s.get("peripheral")})
        g["pins"].append(s["pin"])
        g["signal"].append(s.get("signal") or s.get("id"))
        g["description"] += " %s:%s" % (s.get("id"), s.get("function", ""))
    out = [{"ip": g["ip"], "pins": g["pins"], "signal": "/".join(g["signal"]), "description": g["description"]} for g in groups.values()]
    p = art_dir() / "pin_info.json"
    p.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    kv(pin_info=p, groups=len(out))
    return 0


def cmd_verify_pinmux(args):
    ws, plan, prof, idx, brief, part, board = _context()
    src = read_text(args.pin_mux)
    if not src:
        die("cannot read %s" % args.pin_mux)
    _, funcs = parse_yaml_blocks(src)
    have = flatten(funcs)
    cpins = parse_c_fallback(src)
    ibe = {pdb.canon(p["pin"]): p.get("input_buffer") for p in cpins if p.get("input_buffer")}
    F = Findings()
    if not have:
        F.add("WARN", "NO_TOOLS_YAML", "no Config Tools YAML block: only C-level checks done")
        have = [dict(p, function="C") for p in cpins if p.get("peripheral")]
    by_pin = {}
    for p in have:
        by_pin.setdefault(pdb.canon(p["pin"]), []).append(p)
    planned = set()
    for s in plan.get("signals", []):
        ck = pdb.canon(s.get("pin", ""))
        planned.add(ck)
        got = by_pin.get(ck, [])
        if not got:
            F.add("ERROR", "PIN_NOT_CONFIGURED", "%s (%s) not configured in %s" % (s.get("pin"), s.get("id"), Path(args.pin_mux).name), id=s.get("id"))
            continue
        ok = [g for g in got if pdb.norm_sig(g.get("peripheral")) == pdb.norm_sig(s.get("peripheral"))
              and (not s.get("signal") or not g.get("signal") or pdb.sig_match(s["peripheral"], g["signal"], s["signal"]))]
        if not ok:
            F.add("ERROR", "WRONG_FUNCTION", "%s is %s/%s, plan %s/%s" % (s["pin"], got[0].get("peripheral"), got[0].get("signal"),
                  s.get("peripheral"), s.get("signal")), id=s.get("id"))
            continue
        if s.get("direction") in INPUT_DIRS:
            yb = ok[0].get("input_buffer")
            cb = ibe.get(ck)
            if yb == "disable" or cb == "disable":
                F.add("ERROR", "INPUT_BUFFER_DISABLED", "%s is an input but its input buffer (IBE) is disabled - it will read nothing" % s["pin"], id=s.get("id"))
        F.add("INFO", "PIN_OK", "%s %s/%s in %s" % (s["pin"], ok[0].get("peripheral"), ok[0].get("signal"), ok[0]["function"]), id=s.get("id"))
    board_pins = {pdb.canon(r["pin"]) for r in prof.get("reserved", [])}
    for ck, ps in by_pin.items():
        if ck not in planned and ck not in board_pins:
            F.add("WARN", "EXTRA_PIN", "%s configured as %s/%s but not in hw_plan" % (ps[0]["pin"], ps[0].get("peripheral"), ps[0].get("signal")))
    result = "pass" if F.count("ERROR") == 0 else "fail"
    state.record("hw.verify_pinmux", result=result, file=str(args.pin_mux))
    kv(verify_pinmux=result, errors=F.count("ERROR"), warnings=F.count("WARN"))
    F.print(args.max)
    return 0 if result == "pass" else 1


def wiring_table(plan, prof):
    headers = prof.get("headers") or {}
    header_of = {}
    for conn, pins in headers.items():
        for num, mcu in (pins or {}).items():
            header_of.setdefault(pdb.canon(str(mcu)), []).append("%s-%s" % (conn, num))
    rows = ["| Signal | Function | MCU pin | Header | Peripheral / signal | Connects to | Notes |", "|---|---|---|---|---|---|---|"]
    for s in plan.get("signals", []):
        notes = []
        for k in ("pullup", "ext_voltage_v", "transceiver", "level_shifter"):
            if s.get(k):
                notes.append("%s=%s" % (k, s[k]))
        rows.append("| %s | %s | %s | %s | %s/%s | %s | %s |" % (
            s.get("id"), s.get("function", ""), s.get("pin"), s.get("header") or ",".join(header_of.get(pdb.canon(s.get("pin", "")), [])) or "-",
            s.get("peripheral"), s.get("signal", ""), s.get("ext_device", "-"), "; ".join(notes)))
    return "\n".join(rows)
