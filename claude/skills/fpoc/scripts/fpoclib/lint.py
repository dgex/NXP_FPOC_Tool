"""Bring-up lint: static checks for the mistakes that cost an FAE a day on the bench.

Every rule is a heuristic with a stable id; findings are WARN unless the
evidence is unambiguous. Each message says what to verify, never "it is wrong"
without proof. Rules:

  L01 IRQ_HANDLER_NOT_IN_VECTOR  <name>_IRQHandler defined but no such vector in startup (typo -> DefaultISR)
  L02 IRQ_NOT_ENABLED            handler defined but EnableIRQ(<name>_IRQn) / NVIC_EnableIRQ never called
  L03 CLOCK_ATTACH_MISSING       MCX: LP_FLEXCOMMn/LPUARTn/LPI2Cn/LPSPIn initialised, no clock attach/divider for it
  L04 RESET_RELEASE_MISSING      MCX A/N: peripheral used, no RESET_ReleasePeripheralReset/RESET_PeripheralReset for it
  L05 DMA_BUFFER_CACHEABLE       i.MX RT (D-cache): DMA used, no AT_NONCACHEABLE_SECTION / cache maintenance seen
  L06 STUB_LEFT                  TODO / FIXME / "not implemented" / empty function body in authored code
  L07 DEBUG_CONSOLE_FLOAT        PRINTF("%f") with the SDK debug console (needs PRINTF_FLOAT_ENABLE)
  L08 BLOCKING_DELAY_IN_ISR      SDK_DelayAtLeastUs / busy loop inside an IRQ handler
"""

import os
import re
from pathlib import Path

from .common import kv, die, read_text, Findings, load_json, workspace
from . import state

SKIP_DIRS = {"build", "armgcc", "debug", "release", ".git", "CMakeFiles", "__repo__", "drivers", "device",
             "CMSIS", "utilities", "component", "components", "middleware", "devices"}
GENERATED = {"pin_mux.c", "pin_mux.h", "clock_config.c", "clock_config.h", "peripherals.c", "peripherals.h"}


def _sources(proj):
    out = []
    for root, dirs, files in os.walk(proj, followlinks=False):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not os.path.islink(os.path.join(root, d))]
        for f in files:
            if f.endswith((".c", ".h", ".cpp")):
                out.append(Path(root) / f)
    return out


def _startup_vectors(proj, sdk):
    names = set()
    cands = list(Path(proj).rglob("startup_*.[Sc]"))
    if not cands and sdk:
        cands = list(Path(sdk).glob("devices/**/startup_*.[Sc]"))[:50]
    for c in cands:
        names.update(re.findall(r"\b(\w+_IRQHandler)\b", read_text(c)))
    return names, [str(c) for c in cands[:3]]


def _func_bodies(src):
    """Yield (name, body) for top-level C functions (brace matching, good enough for lint)."""
    for m in re.finditer(r"^[\w\s\*]+?\b(\w+)\s*\([^;{)]*\)\s*\{", src, re.M):
        i, depth = m.end(), 1
        while i < len(src) and depth:
            if src[i] == "{":
                depth += 1
            elif src[i] == "}":
                depth -= 1
            i += 1
        yield m.group(1), src[m.end():i - 1]


def run(proj, soc, sdk=None):
    F = Findings()
    files = _sources(proj)
    if not files:
        die("no C sources under %s" % proj)
    blob = {}
    for f in files:
        blob[f] = read_text(f)
    allsrc = "\n".join(blob.values())
    socu = (soc or "").upper()
    is_mcx = socu.startswith("MCX")
    is_rt = socu.startswith("MIMXRT1")

    defs = dict(re.findall(r"^\s*#define\s+(\w+)\s+\(?\s*(\w+)\s*\)?\s*(?:/[*/].*)?$", allsrc, re.M))

    def resolve(name, depth=0):
        while name in defs and depth < 8:
            name, depth = defs[name], depth + 1
        return name

    vectors, vfiles = _startup_vectors(proj, sdk)
    handlers = {}
    for f, s in blob.items():
        for m in re.finditer(r"^\s*(?:void\s+)(\w+)\s*\(\s*void\s*\)\s*\{", s, re.M):
            real = resolve(m.group(1))
            if real.endswith("_IRQHandler"):
                handlers[real] = (f, m.group(1))
    enabled = {resolve(a) for a in re.findall(r"(?:EnableIRQ|NVIC_EnableIRQ|EnableIRQWithPriority)\s*\(\s*(\w+)", allsrc)}
    for h, (f, written) in handlers.items():
        if vectors and h not in vectors:
            F.add("ERROR", "L01_IRQ_HANDLER_NOT_IN_VECTOR", "%s (%s, written %s) is not a vector name in %s: it will never run" % (h, f.name, written, Path(vfiles[0]).name))
        irq = h[:-len("_IRQHandler")] + "_IRQn"
        uses_transfer_api = re.search(r"_TransferCreateHandle\w*\s*\(", allsrc)
        if irq not in enabled and not uses_transfer_api:
            F.add("WARN", "L02_IRQ_NOT_ENABLED", "%s defined but no EnableIRQ(%s) found - verify the IRQ is enabled" % (h, irq))

    if is_mcx:
        insts = set()
        for ip, arg in re.findall(r"\b(LPUART|LPI2C|LPSPI|LP_FLEXCOMM)_(?:Init|MasterInit|SlaveInit)\s*\(\s*(\w+)", allsrc):
            m = re.search(r"(\d+)$", resolve(arg))
            if m:
                insts.add((ip, m.group(1)))
        for ip, n in sorted(insts):
            if not re.search(r"to_FLEXCOMM%s\b|to_LPUART%s\b|to_LPI2C%s\b|to_LPSPI%s\b|kCLOCK_DivFlexcom%sClk|kCLOCK_DivLPUART%s\b|kCLOCK_DivLPI2C%s\b|kCLOCK_DivLPSPI%s\b|kCLOCK_GateLPUART%s\b|kCLOCK_GateLPI2C%s\b|kCLOCK_GateLPSPI%s\b"
                             % ((n,) * 11), allsrc):
                F.add("WARN", "L03_CLOCK_ATTACH_MISSING", "%s%s initialised but no clock attach/divider/gate for instance %s found (CLOCK_AttachClk / CLOCK_SetClkDiv / CLOCK_EnableClock)" % (ip, n, n))
            if not re.search(r"RESET_(Release)?PeripheralReset\s*\(\s*k\w*(FC|LPUART|LPI2C|LPSPI)%s_RST" % n, allsrc):
                F.add("WARN", "L04_RESET_RELEASE_MISSING", "%s%s: no RESET_ReleasePeripheralReset / RESET_PeripheralReset for it - peripherals can start in reset" % (ip, n))
    if is_rt and re.search(r"\bEDMA_|\bDMA_\w+Init|TransferCreateHandleEDMA|_EDMA\b", allsrc):
        if not re.search(r"AT_NONCACHEABLE_SECTION|AT_QUICKACCESS_SECTION_DATA|DCACHE_(Clean|Invalidate)|SCB_(Clean|Invalidate)DCache|NonCacheable", allsrc):
            F.add("WARN", "L05_DMA_BUFFER_CACHEABLE", "DMA used but buffers are not placed in non-cacheable RAM and no cache maintenance found (RT D-cache: stale data)")

    for f, s in blob.items():
        if f.name in GENERATED:
            continue
        for i, line in enumerate(s.splitlines(), 1):
            if re.search(r"\b(TODO|FIXME|XXX)\b|not implemented|placeholder", line, re.I):
                F.add("WARN", "L06_STUB_LEFT", "%s:%d %s" % (f.name, i, line.strip()[:80]))
        for name, body in _func_bodies(s):
            if not body.strip() and not name.endswith("_IRQHandler") and "fpoc: allow-empty" not in s:
                F.add("WARN", "L06_STUB_LEFT", "%s: %s() has an empty body" % (f.name, name))
            if name.endswith("_IRQHandler") and re.search(r"SDK_DelayAtLeastUs|\bdelay\w*\s*\(|for\s*\([^)]*;[^)]*;[^)]*\)\s*\{?\s*__NOP", body):
                F.add("WARN", "L08_BLOCKING_DELAY_IN_ISR", "%s: blocking delay inside %s" % (f.name, name))
    if re.search(r'PRINTF\s*\(\s*"[^"]*%[0-9.]*f', allsrc) and "PRINTF_FLOAT_ENABLE" not in allsrc:
        F.add("WARN", "L07_DEBUG_CONSOLE_FLOAT", "PRINTF with %f: SDK debug console prints nothing/garbage unless PRINTF_FLOAT_ENABLE=1 is defined")
    return F, len(files)


def cmd_lint(args):
    proj = args.project or state.config_get("project_dir")
    if not proj:
        die("give --project")
    brief = load_json(workspace() / "brief.json", {}) or {}
    F, n = run(proj, args.soc or brief.get("soc"), brief.get("sdk_path"))
    result = "pass" if F.count("ERROR") == 0 else "fail"
    state.record("lint", result=result, errors=F.count("ERROR"), warnings=F.count("WARN"))
    kv(lint=result, files=n, errors=F.count("ERROR"), warnings=F.count("WARN"))
    F.print(args.max)
    return 0 if result == "pass" else 1
