"""Preflight: which tools are present. One call, compact output, no installs."""

import glob
import os
import platform
import shutil
import sys
from pathlib import Path

from .common import kv, load_json, workspace

# name -> (required?, candidate executables)
TOOLS = {
    "cmake": (True, ["cmake"]),
    "ninja": (False, ["ninja"]),
    "arm_gcc": (True, ["arm-none-eabi-gcc"]),
    "west": (False, ["west"]),
    "linkserver": (False, ["LinkServer", "linkserver"]),
    "jlink": (False, ["JLinkExe", "JLink", "JLink.exe"]),
    "pyocd": (False, ["pyocd"]),
    "git": (False, ["git"]),
}

EXTRA_DIRS = {
    "arm_gcc": ["~/.mcuxpressotools/arm-gnu-toolchain-*/bin",
                "/opt/arm-gnu-toolchain-*/bin", "/usr/local/arm-gnu-toolchain-*/bin",
                "C:/Users/*/.mcuxpressotools/arm-gnu-toolchain-*/bin"],
    "cmake": ["~/.mcuxpressotools/cmake-*/bin"],
    "ninja": ["~/.mcuxpressotools/ninja-*"],
    "linkserver": ["/usr/local/LinkServer*", "C:/NXP/LinkServer*", "/Applications/LinkServer*"],
    "jlink": ["/opt/SEGGER/JLink*", "C:/Program Files/SEGGER/JLink*", "/Applications/SEGGER/JLink*"],
}


def find_tool(name, overrides):
    if overrides.get(name):
        p = Path(os.path.expanduser(overrides[name]))
        if p.is_file():
            return str(p)
        for exe in TOOLS[name][1]:
            for cand in (p / exe, p / (exe + ".exe")):
                if cand.is_file():
                    return str(cand)
    for exe in TOOLS[name][1]:
        hit = shutil.which(exe)
        if hit:
            return hit
    for pattern in EXTRA_DIRS.get(name, []):
        for d in sorted(glob.glob(os.path.expanduser(pattern)), reverse=True):
            for exe in TOOLS[name][1]:
                for cand in (Path(d) / exe, Path(d) / (exe + ".exe")):
                    if cand.is_file():
                        return str(cand)
    return None


def cmd_env(args):
    brief = load_json(workspace() / "brief.json", {}) or {}
    overrides = brief.get("tools", {}) or {}
    missing_req = []
    kv(os=platform.system(), python=sys.version.split()[0])
    for name, (req, _) in TOOLS.items():
        hit = find_tool(name, overrides)
        kv(**{"tool_" + name: hit or "missing"})
        if req and not hit:
            missing_req.append(name)
    if not any(find_tool(n, overrides) for n in ("linkserver", "jlink", "pyocd")):
        print("WARN[NO_FLASH_TOOL] no LinkServer / J-Link / pyOCD found: build only, flash by hand")
    kv(armgcc_dir=os.environ.get("ARMGCC_DIR", "unset"))
    for mod in ("serial",):
        try:
            __import__(mod)
            kv(**{"py_" + mod: "ok"})
        except ImportError:
            kv(**{"py_" + mod: "missing (pip install pyserial) - needed for console capture"})
    sdk = brief.get("sdk_path")
    if sdk and not str(sdk).startswith("<"):
        kv(sdk=("ok " + sdk) if Path(sdk).is_dir() else "NOT FOUND " + sdk)
    result = "fail" if missing_req else "pass"
    kv(env_result=result, missing=",".join(missing_req) or "-")
    return 0 if result == "pass" else 1
