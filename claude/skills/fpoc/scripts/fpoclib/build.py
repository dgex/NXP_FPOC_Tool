"""Build runner + log digest. The full log goes to a file; the agent sees ~15 lines.

A raw ARM GCC / CMake log for an SDK project is thousands of lines; pasting it
into the context is the second-biggest token sink after SDK browsing. The
digest keeps: result, unique errors (file:line), top warnings, linker memory
use, the ELF path, and a one-line FAE hint for the classic failures.
"""

import os
import platform
import re
import shlex
import subprocess
import time
from pathlib import Path

from .common import art_dir, kv, die, read_text
from . import state

_DIAG = re.compile(r"^(?P<file>[^\s:][^:]*?):(?P<line>\d+):(?:(?P<col>\d+):)?\s*(?P<kind>fatal error|error|warning):\s*(?P<msg>.+)$")
_LINK = re.compile(r"(undefined reference to [`'][^`']+[`']|multiple definition of [`'][^`']+[`']|region [`']\S+[`'] overflowed by \d+ bytes|cannot find -l\S+|No rule to make target .+)")
_CMAKE = re.compile(r"^CMake Error(?: at (?P<where>[^:]+:\d+))?.*$")
_MEM_HDR = re.compile(r"^\s*Memory region\s+Used Size", re.I)
_MEM_ROW = re.compile(r"^\s*(\S+):\s+(\d+\s*\w*B)\s+(\d+\s*\w*B)\s+([\d.]+%)")

HINTS = [
    (r"undefined reference to [`']([A-Z0-9]+)_\w+", "driver source not in the build: add the fsl_<ip>.c driver (CMake/Kconfig component) for '{0}'"),
    (r"fsl_(\w+)\.h: No such file", "driver header missing: enable the {0} driver component / add its include dir"),
    (r"region [`'](\S+)[`'] overflowed", "image does not fit {0}: check linker file, -Os, remove debug console float printf, or move data to another RAM"),
    (r"multiple definition of [`'](\w+)[`']", "{0} defined twice: a source is added twice or a header defines (not declares) it"),
    (r"implicit declaration of function [`'](\w+)[`']", "missing #include for {0} (or wrong driver API name for this SDK version)"),
]


def digest(text, max_err=10, max_warn=5):
    errs, warns, mem, seen = [], [], [], set()
    lines = text.splitlines()
    for i, l in enumerate(lines):
        m = _DIAG.match(l.strip())
        if m:
            key = (m.group("file"), m.group("line"), m.group("msg"))
            if key in seen:
                continue
            seen.add(key)
            item = "%s:%s: %s" % (Path(m.group("file")).name, m.group("line"), m.group("msg").strip())
            (warns if m.group("kind") == "warning" else errs).append(item)
            continue
        m = _LINK.search(l)
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            errs.append("ld: " + m.group(1))
            continue
        m = _CMAKE.match(l.strip())
        if m:
            nxt = " ".join(x.strip() for x in lines[i + 1:i + 3] if x.strip())
            errs.append("cmake: %s %s" % (m.group("where") or "", nxt[:160]))
            continue
        if _MEM_HDR.match(l):
            for r in lines[i + 1:i + 12]:
                mm = _MEM_ROW.match(r)
                if mm:
                    mem.append("%s %s/%s (%s)" % mm.groups())
    hints = []
    blob = "\n".join(errs)
    for rx, h in HINTS:
        m = re.search(rx, blob)
        if m:
            hints.append(h.format(*m.groups()))
    return errs[:max_err], len(errs), warns[:max_warn], len(warns), mem, hints


def default_cmd(proj):
    p = Path(proj)
    win = platform.system() == "Windows"
    for d in (p / "armgcc", p):
        s = d / ("build_debug.bat" if win else "build_debug.sh")
        if s.is_file():
            return (str(s) if win else "bash " + shlex.quote(str(s))), str(d)
    if (p / "CMakePresets.json").is_file():
        return "cmake --preset debug && cmake --build --preset debug", str(p)
    if (p / "CMakeLists.txt").is_file():
        return ("cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=debug "
                "-DCMAKE_TOOLCHAIN_FILE=$ARMGCC_TOOLCHAIN_FILE && cmake --build build"), str(p)
    return None, str(p)


def newest_elf(proj, since):
    best = None
    for root, _, files in os.walk(proj):
        for f in files:
            if f.endswith((".elf", ".axf")):
                fp = Path(root) / f
                if fp.stat().st_mtime >= since - 1 and (best is None or fp.stat().st_mtime > best.stat().st_mtime):
                    best = fp
    return best


def cmd_build(args):
    proj = args.project or state.config_get("project_dir")
    if not proj:
        die("give --project or `fpoc.py config --set project_dir=...`")
    cmd = args.cmd or state.config_get("build_cmd")
    cwd = args.cwd or state.config_get("build_cwd")
    if not cmd:
        cmd, cwd2 = default_cmd(proj)
        cwd = cwd or cwd2
        if not cmd:
            die("no build script/CMakeLists found in %s: pass --cmd" % proj)
    cwd = cwd or proj
    logs = art_dir() / "logs"
    logs.mkdir(exist_ok=True)
    n = len(list(logs.glob("build_*.log"))) + 1
    log = logs / ("build_%03d.log" % n)
    t0 = time.time()
    try:
        r = subprocess.run(cmd, shell=True, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=args.timeout, universal_newlines=True, errors="replace")
        out, rc = r.stdout, r.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = (e.stdout or "") + "\nTIMEOUT", 124
    log.write_text("$ %s\n(cwd %s)\n%s" % (cmd, cwd, out), encoding="utf-8")
    errs, ne, warns, nw, mem, hints = digest(out)
    elf = newest_elf(proj, t0) if rc == 0 else None
    result = "pass" if rc == 0 and ne == 0 else "fail"
    if result == "pass" and args.max_warnings is not None and nw > args.max_warnings:
        result = "fail"
        hints.append("warning budget exceeded (%d > %d)" % (nw, args.max_warnings))
    state.record("build", result=result, rc=rc, errors=ne, warnings=nw, elf=str(elf) if elf else None, log=str(log))
    if result == "pass" and elf:
        state.config_set("elf", str(elf))
    kv(build=result, rc=rc, errors=ne, warnings=nw, seconds=int(time.time() - t0), elf=elf or "-", log=log)
    for e in errs:
        print("E " + e)
    for w in warns:
        print("W " + w)
    for m in mem:
        print("MEM " + m)
    for h in hints:
        print("HINT " + h)
    if result == "fail" and not errs:
        tail = [l for l in out.splitlines() if l.strip()][-8:]
        for l in tail:
            print("TAIL " + l[:200])
    return 0 if result == "pass" else 1


def cmd_digest(args):
    text = read_text(args.log)
    errs, ne, warns, nw, mem, hints = digest(text)
    kv(errors=ne, warnings=nw)
    for e in errs:
        print("E " + e)
    for w in warns:
        print("W " + w)
    for m in mem:
        print("MEM " + m)
    for h in hints:
        print("HINT " + h)
    return 0 if ne == 0 else 1
