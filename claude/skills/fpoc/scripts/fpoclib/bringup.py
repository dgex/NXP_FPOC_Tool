"""Bring-up helpers: flash, console capture with an expected pattern, fault decode.

Flashing touches the FAE's hardware, so the skill asks once ("board + probe
connected?") and records the answer; these commands never pick a device name by
themselves - it comes from the config (`flash_device`) set from the probe tool's
own device list (`fpoc.py flash --list`).
"""

import re
import shlex
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .common import art_dir, kv, die, workspace, load_json
from . import state
from .env import find_tool

# --------------------------------------------------------------------------- flash


def _flash_cmd(tool, exe, device, elf, probe=None):
    if tool == "linkserver":
        c = [exe, "flash"]
        if probe:
            c += ["--probe", probe]
        return c + [device, "load", elf]
    if tool == "pyocd":
        c = [exe, "flash", "-t", device]
        if probe:
            c += ["-u", probe]
        return c + [elf]
    if tool == "jlink":
        script = Path(tempfile.mkdtemp()) / "flash.jlink"
        script.write_text("r\nh\nloadfile %s\nr\ng\nexit\n" % elf, encoding="utf-8")
        c = [exe, "-NoGui", "1", "-ExitOnError", "1", "-device", device, "-if", "SWD", "-speed", "4000",
             "-autoconnect", "1", "-CommandFile", str(script)]
        if probe:
            c[1:1] = ["-USB", probe]
        return c
    die("unknown flash tool %s" % tool)


def cmd_flash(args):
    brief = load_json(workspace() / "brief.json", {}) or {}
    overrides = brief.get("tools", {}) or {}
    tool = args.tool or state.config_get("flash_tool")
    if not tool:
        for t in ("linkserver", "jlink", "pyocd"):
            if find_tool(t, overrides):
                tool = t
                break
    if not tool:
        die("no LinkServer / J-Link / pyOCD found (fpoc.py env)")
    exe = find_tool(tool, overrides)
    if not exe:
        die("%s not found" % tool)
    if args.list:
        cmd = {"linkserver": [exe, "devices"], "pyocd": [exe, "list", "--targets"],
               "jlink": None}[tool]
        if cmd is None:
            die("J-Link: pick the name from SEGGER's device list (JLinkExe -> 'expdevlist') and set flash_device")
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=120)
        hits = [l for l in r.stdout.splitlines() if not args.filter or args.filter.lower() in l.lower()]
        kv(tool=tool, matches=len(hits))
        for l in hits[:15]:
            print(l)
        return 0
    device = args.device or state.config_get("flash_device")
    if not device:
        die("no device name: run `fpoc.py flash --list --filter <part>` and set flash_device")
    elf = args.elf or state.config_get("elf")
    if not elf or not Path(elf).is_file():
        die("no ELF (build first or pass --elf)")
    cmd = _flash_cmd(tool, exe, device, elf, args.probe or state.config_get("probe"))
    if args.dry_run:
        kv(flash="dry-run", cmd=" ".join(shlex.quote(c) for c in cmd))
        return 0
    logs = art_dir() / "logs"
    logs.mkdir(exist_ok=True)
    log = logs / ("flash_%d.log" % int(time.time()))
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True,
                       timeout=args.timeout, errors="replace")
    log.write_text(" ".join(cmd) + "\n" + r.stdout, encoding="utf-8")
    result = "pass" if r.returncode == 0 else "fail"
    state.record("flash", result=result, tool=tool, device=device, elf=elf, log=str(log))
    kv(flash=result, tool=tool, device=device, rc=r.returncode, log=log)
    if result == "fail":
        for l in [l for l in r.stdout.splitlines() if l.strip()][-8:]:
            print("TAIL " + l[:200])
        print("HINT probe held by another debugger? wrong device name? board powered? (check USB/jumpers)")
    return 0 if result == "pass" else 1

# --------------------------------------------------------------------------- serial

PROBE_VIDS = {0x1FC9: "NXP MCU-Link/LPC-Link2", 0x0D28: "DAPLink", 0x1366: "SEGGER J-Link", 0x0403: "FTDI"}


def cmd_serial(args):
    try:
        import serial
        import serial.tools.list_ports as lp
    except ImportError:
        die("pyserial missing: pip install pyserial")
    if args.list:
        for p in lp.comports():
            tag = PROBE_VIDS.get(p.vid or 0, "")
            print("%s vid=%s pid=%s %s %s" % (p.device, hex(p.vid) if p.vid else "-", hex(p.pid) if p.pid else "-", tag, p.description))
        return 0
    port = args.port or state.config_get("serial_port")
    if not port:
        cands = [p.device for p in lp.comports() if (p.vid or 0) in PROBE_VIDS]
        if len(cands) != 1:
            die("serial port ambiguous (%s): pass --port or set serial_port" % (",".join(cands) or "none found"))
        port = cands[0]
    baud = int(args.baud or state.config_get("baud") or 115200)
    pat = re.compile(args.expect) if args.expect else None
    logs = art_dir() / "logs"
    logs.mkdir(exist_ok=True)
    log = logs / ("serial_%d.log" % int(time.time()))
    buf, matched = "", None
    with serial.Serial(port, baud, timeout=0.2) as ser:
        if args.send:
            ser.write(args.send.encode().decode("unicode_escape").encode())
        end = time.time() + args.timeout
        while time.time() < end:
            chunk = ser.read(4096).decode("utf-8", errors="replace")
            if chunk:
                buf += chunk
                if pat:
                    m = pat.search(buf)
                    if m:
                        matched = m.group(0)
                        break
    log.write_text(buf, encoding="utf-8")
    result = "pass" if (matched or (not pat and buf)) else "fail"
    state.record("serial", result=result, port=port, expect=args.expect, log=str(log))
    kv(serial=result, port=port, baud=baud, bytes=len(buf), match=matched or "-", log=log)
    for l in buf.splitlines()[-args.tail:]:
        print("RX " + l[:160])
    if result == "fail":
        print("HINT no/wrong output: baud? console instance in board.h vs pin mux? clocks? hard fault (run `fpoc.py fault`)?")
    return 0 if result == "pass" else 1

# --------------------------------------------------------------------------- fault decode

CFSR_BITS = {
    0: ("IACCVIOL", "MPU/XN violation on instruction fetch - jump to non-executable memory or bad function pointer"),
    1: ("DACCVIOL", "MPU violation on data access"),
    3: ("MUNSTKERR", "MPU fault while unstacking exception return - corrupted stack"),
    4: ("MSTKERR", "MPU fault while stacking - stack overflow into protected region"),
    5: ("MLSPERR", "MPU fault during lazy FP state preservation"),
    7: ("MMARVALID", "MMFAR holds the faulting address"),
    8: ("IBUSERR", "bus error on instruction fetch - executing from unmapped/unpowered memory (XIP flash not configured?)"),
    9: ("PRECISERR", "precise data bus error - BFAR is the address; a peripheral access with its CLOCK GATE OFF or held in RESET is the #1 cause"),
    10: ("IMPRECISERR", "imprecise bus error (buffered write) - typical: write to a peripheral whose clock is off; fault PC is AFTER the culprit"),
    11: ("UNSTKERR", "bus fault on exception return unstacking - stack corrupted"),
    12: ("STKERR", "bus fault on exception entry stacking - stack pointer invalid / overflow"),
    13: ("LSPERR", "bus fault during lazy FP preservation"),
    15: ("BFARVALID", "BFAR holds the faulting address"),
    16: ("UNDEFINSTR", "undefined instruction - corrupted code, wrong core/FPU build flags, or jump to data"),
    17: ("INVSTATE", "invalid state (Thumb bit clear) - calling a bad function pointer / vector entry without bit0=1"),
    18: ("INVPC", "invalid EXC_RETURN - corrupted LR/stack in an ISR"),
    19: ("NOCP", "coprocessor access while disabled - FPU used but not enabled (CPACR) or wrong -mfloat-abi"),
    20: ("STKOF", "stack overflow detected by stack limit register (Armv8-M) - increase stack size"),
    24: ("UNALIGNED", "unaligned access with UNALIGN_TRP set, or LDM/STRD on unaligned address (packed struct cast?)"),
    25: ("DIVBYZERO", "integer divide by zero with DIV_0_TRP set"),
}
HFSR_BITS = {1: ("VECTTBL", "bus fault reading the vector table - VTOR wrong / image not at expected address"),
             30: ("FORCED", "escalated configurable fault - decode CFSR"),
             31: ("DEBUGEVT", "debug event (breakpoint without debugger attached?)")}
SFSR_BITS = {0: ("INVEP", "non-secure code called a secure address that is not a valid SG entry"),
             1: ("INVIS", "invalid integrity signature on exception return"),
             2: ("INVER", "invalid exception return"),
             3: ("AUVIOL", "attribution unit violation - NS access to Secure memory (SAU/TrustZone config)"),
             4: ("INVTRAN", "invalid transition secure<->non-secure"),
             5: ("LSPERR", "lazy state preservation error"),
             6: ("SFARVALID", "SFAR holds the address"),
             7: ("LSERR", "lazy state error")}


def _bits(val, table):
    return [(n, t[0], t[1]) for n, t in sorted(table.items()) if val & (1 << n)]


def region_of(addr):
    if addr is None:
        return None
    if 0x40000000 <= addr < 0x60000000:
        return "PERIPHERAL space: enable that peripheral's clock (CLOCK_EnableClock / CLOCK_AttachClk + divider) and release its reset before touching it"
    if 0x60000000 <= addr < 0xA0000000:
        return "external memory window (FlexSPI/SEMC): memory not initialised or not populated"
    if addr < 0x00000100:
        return "near address 0: NULL pointer dereference"
    if 0xE0000000 <= addr:
        return "system/PPB region"
    return None


def cmd_fault(args):
    def h(x):
        return int(x, 16) if x else None
    cfsr, hfsr, mmfar, bfar, sfsr, sfar = map(h, (args.cfsr, args.hfsr, args.mmfar, args.bfar, args.sfsr, args.sfar))
    kv(cfsr=args.cfsr or "-", hfsr=args.hfsr or "-")
    likely = []
    if hfsr is not None:
        for n, name, why in _bits(hfsr, HFSR_BITS):
            print("HFSR.%s %s" % (name, why))
    if cfsr is not None:
        for n, name, why in _bits(cfsr, CFSR_BITS):
            print("CFSR.%s %s" % (name, why))
        if cfsr & (1 << 7) and mmfar is not None:
            print("MMFAR=0x%08X %s" % (mmfar, region_of(mmfar) or ""))
        if cfsr & (1 << 15) and bfar is not None:
            r = region_of(bfar)
            print("BFAR=0x%08X %s" % (bfar, r or ""))
            if r:
                likely.append(r)
        if cfsr & (1 << 10):
            likely.append("imprecise: set SCB->ACTLR DISDEFWBUF (M4/M7) temporarily to make it precise, or look just BEFORE the fault PC")
        if cfsr & (1 << 19):
            likely.append("enable FPU early (SystemInit does it in SDK startup) and match -mfloat-abi/-mfpu with the SDK toolchain file")
        if cfsr & ((1 << 12) | (1 << 20) | (1 << 4)):
            likely.append("stack: raise stack size in linker/CMake (__stack_size__), check large local arrays and RTOS task stacks")
    if sfsr is not None:
        for n, name, why in _bits(sfsr, SFSR_BITS):
            print("SFSR.%s %s" % (name, why))
        if sfar is not None and sfsr & (1 << 6):
            print("SFAR=0x%08X" % sfar)
    if args.pc:
        print("PC=%s LR=%s" % (args.pc, args.lr or "-"))
        a2l = shutil.which("arm-none-eabi-addr2line")
        elf = args.elf or state.config_get("elf")
        if a2l and elf and Path(elf).is_file():
            for a in (args.pc, args.lr):
                if a:
                    r = subprocess.run([a2l, "-f", "-C", "-e", elf, a], stdout=subprocess.PIPE, universal_newlines=True)
                    print("SRC %s -> %s" % (a, " ".join(r.stdout.split())))
    for l in likely:
        print("LIKELY " + l)
    state.record("fault", cfsr=args.cfsr, hfsr=args.hfsr, bfar=args.bfar)
    return 0
