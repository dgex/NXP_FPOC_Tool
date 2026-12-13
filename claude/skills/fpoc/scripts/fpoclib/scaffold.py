"""Scaffold: start the POC from the closest SDK example, outside the (read-only) SDK.

Preferred route is the MCUXpresso for VS Code "import example as freestanding"
(MCP `mcuxpresso_importExampleFromRepo`, appType Freestanding) when available;
this script is the deterministic fallback and records provenance either way.

classic SDK 2.x: copies <board>/<cat>/<example>/ to ./project/<name>/ and rewrites
  every relative path that pointed back into the SDK (../../../../..) to an
  absolute SDK path, so the copy builds exactly like the original.
west SDK (24.x+): copies the generic + board-specific example folders and sets
  a `west build` command; flagged as assisted - prefer the VS Code import.
"""

import os
import re
import shutil
from pathlib import Path

from .common import art_dir, kv, die, save_json, workspace, now, load_json
from . import sdk_index, state

_REL = re.compile(r"\$\{ProjDirPath\}/((?:\.\./)+[^\s\)\"';]*)")
_REL_SH = re.compile(r"((?:\.\./){2,}[\w./\-]*)")
IGNORE = shutil.ignore_patterns("build", "debug", "release", "CMakeFiles", "*.o", "*.elf", "*.axf", "iar", "mdk", "mcux")


def _rewrite(file, orig_dir, example_root, sdk_root, shell):
    text = file.read_text(encoding="utf-8", errors="replace")
    n = 0

    def absify(rel):
        target = (orig_dir / rel).resolve()
        try:
            target.relative_to(example_root.resolve())
            return None                       # stays inside the copied example
        except ValueError:
            return target.as_posix()

    def sub_cmake(m):
        nonlocal n
        a = absify(m.group(1))
        if a is None:
            return m.group(0)
        n += 1
        return a

    def sub_sh(m):
        nonlocal n
        a = absify(m.group(1))
        if a is None:
            return m.group(0)
        n += 1
        return a

    new = _REL_SH.sub(sub_sh, text) if shell else _REL.sub(sub_cmake, text)
    if n:
        file.write_text(new, encoding="utf-8")
    return n


def cmd_scaffold(args):
    idx = sdk_index.load_index()
    ok, why = state.gate_ok(2)
    if not ok and not args.force:
        die("scaffold refused: " + why, 1)
    brief = load_json(workspace() / "brief.json", {}) or {}
    board = sdk_index._pick_board(idx, args.board or brief.get("sdk_board") or brief.get("board"))
    ex = next((e for e in idx["boards"][board]["examples"] if e["name"] == args.example or e["rel"] == args.example), None)
    if not ex:
        die("example %s not in index for %s (use `fpoc.py sdk find`)" % (args.example, board))
    name = args.name or state.load().get("name") or ex["name"] + "_poc"
    dest = workspace() / "project" / name
    if dest.exists():
        die("%s exists - pick another --name or delete it yourself" % dest)
    sdk_root = Path(idx["base"])
    rewrites = 0
    if idx["flavor"] == "classic":
        src = Path(ex["dirs"][0])
        shutil.copytree(str(src), str(dest), ignore=IGNORE)
        for f in dest.rglob("*"):
            if not f.is_file():
                continue
            orig = src / f.relative_to(dest)
            if f.name == "CMakeLists.txt" or f.suffix == ".cmake":
                rewrites += _rewrite(f, orig.parent, src, sdk_root, shell=False)
            elif f.suffix in (".sh", ".bat", ".cmd"):
                rewrites += _rewrite(f, orig.parent, src, sdk_root, shell=True)
        build_cmd, build_cwd, mode = None, None, "copied+rewritten"
    else:
        dest.mkdir(parents=True)
        for d in ex["dirs"]:
            if d and Path(d).is_dir():
                for item in Path(d).iterdir():
                    t = dest / item.name
                    if item.is_dir():
                        shutil.copytree(str(item), str(t), ignore=IGNORE, dirs_exist_ok=True)
                    else:
                        shutil.copy2(str(item), str(t))
        build_cmd = "west build -b %s -p always -d %s %s" % (board, (dest / "build").as_posix(), dest.as_posix())
        build_cwd = str(sdk_root.parent if (sdk_root.parent / ".west").exists() else sdk_root)
        mode = "assisted (verify build; prefer MCUXpresso VS Code freestanding import)"
    prov = {"created": now(), "example": ex["name"], "rel": ex["rel"], "board": board,
            "sdk": idx["sdk"], "sdk_version": idx["version"], "flavor": idx["flavor"],
            "mode": mode, "path_rewrites": rewrites, "project": str(dest)}
    save_json(art_dir() / "provenance.json", prov)
    st = state.load()
    st.setdefault("config", {}).update({"project_dir": str(dest)})
    if build_cmd:
        st["config"].update({"build_cmd": build_cmd, "build_cwd": build_cwd})
    if 2 not in st["done"]:
        st["done"].append(2)
    st["stage"] = max(st["stage"], 3)
    state.event(st, "scaffold", example=ex["name"], project=str(dest))
    state.save(st)
    kv(scaffold="ok", project=dest, from_example=ex["rel"], mode=mode, path_rewrites=rewrites,
       next="replace demo behaviour with the POC features; keep SDK structure; then `fpoc.py build`")
    return 0
