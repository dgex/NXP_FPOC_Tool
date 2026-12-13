"""Customer package: firmware + prebuilt binary + README (wiring, demo steps,
limitations) + HW report, checked for leaks before zipping.

Checks (WARN unless noted):
  D01 ABS_PATH        absolute user paths left in text files (C:\\Users\\..., /home/...)
  D02 SCRUB_TERM      a brief.scrub_terms word found (internal code names, other customers)  -> ERROR
  D03 CONFIDENTIAL    'Confidential' / 'Internal use' markings in the package
  D04 STUB_LEFT       TODO / FIXME in authored sources
  D05 NO_PASSING_BUILD / D06 HW_GATE_NOT_APPROVED   process gaps, shown in the README too
"""

import os
import re
import shutil
import zipfile
from pathlib import Path

from .common import art_dir, kv, die, load_json, workspace, Findings, now, read_text
from . import state, hw_guard

TEXT_EXT = {".c", ".h", ".cpp", ".txt", ".md", ".cmake", ".sh", ".bat", ".json", ".yml", ".yaml", ".mex", ".ld", ".conf", ".cfg", ""}
TEMPLATE = Path(__file__).resolve().parents[3] / "fpoc-deliver" / "templates" / "README.customer.md"
EXCLUDE_DIRS = {"build", "debug", "release", "CMakeFiles", ".git", ".vscode", "__repo__"}


def _copy_project(src, dst, sdk_root):
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for f in files:
            if f.endswith((".o", ".d", ".elf", ".axf", ".map", ".bin", ".hex")):
                continue
            s = Path(root) / f
            t = Path(dst) / s.relative_to(src)
            t.parent.mkdir(parents=True, exist_ok=True)
            if sdk_root and s.suffix in (".cmake", ".txt", ".sh", ".bat", ".cmd", ".json"):
                txt = read_text(s)
                if sdk_root in txt:
                    rep = {".sh": "${SdkRootDirPath}", ".bat": "%SdkRootDirPath%", ".cmd": "%SdkRootDirPath%"}.get(s.suffix, "$ENV{SdkRootDirPath}")
                    t.write_text(txt.replace(sdk_root, rep), encoding="utf-8")
                    continue
            shutil.copy2(str(s), str(t))


def _scan(pkg, scrub):
    F = Findings()
    abs_re = re.compile(r"([A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+|/home/[^/\s\"']+|/Users/[^/\s\"']+)")
    for root, _, files in os.walk(pkg):
        for f in files:
            p = Path(root) / f
            if p.suffix.lower() not in TEXT_EXT or p.stat().st_size > 2_000_000:
                continue
            txt = read_text(p)
            rel = p.relative_to(pkg)
            m = abs_re.search(txt)
            if m:
                F.add("WARN", "D01_ABS_PATH", "%s contains %s" % (rel, m.group(1)))
            for term in scrub:
                if term and re.search(re.escape(term), txt, re.I):
                    F.add("ERROR", "D02_SCRUB_TERM", "%s contains scrub term '%s'" % (rel, term))
            if re.search(r"\b(company confidential|nxp confidential|internal use only)\b", txt, re.I):
                F.add("WARN", "D03_CONFIDENTIAL", "%s carries a confidentiality marking" % rel)
            if p.suffix in (".c", ".h") and f not in ("pin_mux.c", "clock_config.c") and re.search(r"\b(TODO|FIXME)\b", txt):
                F.add("WARN", "D04_STUB_LEFT", "%s has TODO/FIXME" % rel)
    return F


def _bullets(items, key=None):
    out = []
    for i in items or []:
        if isinstance(i, dict):
            out.append("- %s%s" % (i.get(key or "text") or i.get("name") or i, (" - status: **%s**" % i["status"]) if i.get("status") else ""))
        else:
            out.append("- %s" % i)
    return "\n".join(out) or "- (none)"


def cmd_deliver(args):
    ws = workspace()
    st = state.load()
    brief = load_json(ws / "brief.json", {}) or {}
    plan = load_json(ws / "hw_plan.json", {}) or {}
    prof = load_json(art_dir() / "board_profile.json", {}) or {}
    prov = load_json(art_dir() / "provenance.json", {}) or {}
    proj = st.get("config", {}).get("project_dir")
    if not proj or not Path(proj).is_dir():
        die("no project (scaffold first)")
    F = Findings()
    builds = [e for e in st.get("events", []) if e["kind"] == "build"]
    if not builds or builds[-1].get("result") != "pass":
        F.add("WARN", "D05_NO_PASSING_BUILD", "last build did not pass")
    if state.hw_gate_state(st) != "approved":
        F.add("WARN", "D06_HW_GATE_NOT_APPROVED", "HW gate %s" % state.hw_gate_state(st))
    name = st.get("name") or Path(proj).name
    ver = args.version
    pkg = ws / "deliver" / ("%s_fpoc_%s" % (name, ver))
    if pkg.exists():
        shutil.rmtree(str(pkg))
    _copy_project(proj, pkg / "firmware", prov.get("sdk"))
    elf = st.get("config", {}).get("elf")
    if elf and Path(elf).is_file():
        (pkg / "binaries").mkdir(parents=True, exist_ok=True)
        shutil.copy2(elf, str(pkg / "binaries" / Path(elf).name))
    rep = art_dir() / "hw_report.md"
    if rep.exists():
        (pkg / "docs").mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(rep), str(pkg / "docs" / "hw_check_report.md"))
    last_build = builds[-1] if builds else {}
    waivers = plan.get("waivers", [])
    fills = {
        "NAME": name, "VERSION": ver, "DATE": now()[:10],
        "CUSTOMER": brief.get("customer_alias", ""), "USE_CASE": brief.get("use_case", ""),
        "BOARD": brief.get("board", ""), "SOC": brief.get("soc", ""),
        "SDK_VERSION": prov.get("sdk_version", "?"), "BASE_EXAMPLE": prov.get("rel", "?"),
        "FEATURES": _bullets(brief.get("features"), "name"),
        "ACCEPTANCE": _bullets(brief.get("demo_acceptance"), "text"),
        "OUT_OF_SCOPE": _bullets(brief.get("out_of_scope")),
        "LIMITATIONS": _bullets(brief.get("limitations")),
        "WIRING": hw_guard.wiring_table(plan, prof),
        "WAIVERS": _bullets(["%s on %s: %s" % (w.get("code"), w.get("pin", "-"), w.get("reason")) for w in waivers]),
        "BUILD_STATUS": "%s (errors %s, warnings %s)" % (last_build.get("result", "not run"), last_build.get("errors", "?"), last_build.get("warnings", "?")),
        "BINARY": Path(elf).name if elf else "(none)",
        "PROCESS_GAPS": _bullets([i["msg"] for i in F.items]) if F.items else "- none",
    }
    tpl = read_text(TEMPLATE) or "# {{NAME}}\n"
    for k, v in fills.items():
        tpl = tpl.replace("{{%s}}" % k, str(v))
    (pkg / "README.md").write_text(tpl, encoding="utf-8")
    scan = _scan(pkg, brief.get("scrub_terms", []))
    F.items += scan.items
    zpath = ws / "deliver" / ("%s_fpoc_%s.zip" % (name, ver))
    if F.count("ERROR") == 0:
        with zipfile.ZipFile(str(zpath), "w", zipfile.ZIP_DEFLATED) as z:
            for root, _, files in os.walk(pkg):
                for f in files:
                    p = Path(root) / f
                    z.write(str(p), str(p.relative_to(pkg.parent)))
    result = "pass" if F.count("ERROR") == 0 else "fail"
    state.record("deliver", result=result, package=str(zpath) if result == "pass" else None)
    kv(deliver=result, package=zpath if result == "pass" else "-", folder=pkg,
       errors=F.count("ERROR"), warnings=F.count("WARN"))
    F.print(args.max)
    return 0 if result == "pass" else 1
