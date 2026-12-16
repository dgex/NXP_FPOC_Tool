"""Register J-Link for Vero Coder on Windows. Also runs as a standalone repair."""

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def jlink_entry(report):
    node = shutil.which("node")
    if not node:
        raise ValueError("Node.js is missing. Install it and restart the shell")
    code = shutil.which("code")
    if not code:
        raise ValueError("VS Code command not found")
    out = subprocess.run(
        [code, "--list-extensions", "--show-versions"],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    ).stdout
    versions = re.findall(
        r"^klievan\.jlink-mcp@([0-9]+(?:\.[0-9]+)+)$", out, re.IGNORECASE | re.MULTILINE
    )
    if len(versions) != 1:
        raise ValueError("No unique installed version of Klievan.jlink-mcp")
    base = Path.home() / ".vscode/extensions"
    candidates = [
        d / "out/mcp/standalone.js"
        for d in base.glob("klievan.jlink-mcp-" + versions[0] + "*")
        if d.name.removeprefix("klievan.jlink-mcp-").split("-")[0] == versions[0]
        and (d / "out/mcp/standalone.js").is_file()
    ]
    if len(candidates) != 1:
        raise ValueError("Cannot determine J-Link standalone.js. See docs/SETUP.md")
    entry = {"command": node, "args": [str(candidates[0].resolve())], "required": False}
    if report.get("segger"):
        entry["env"] = {"JLINK_INSTALL_DIR": report["segger"]}
    return entry


def settings_path():
    base = os.getenv("APPDATA")
    if not base or not Path(base).is_absolute():
        raise ValueError("Run on Windows with APPDATA set in the Vero user's session")
    return Path(base) / "Code/User/globalStorage/ace-dma.vero-dev/settings/vero_mcp_settings.json"


def vero_entry():
    folders = [
        folder
        for key in ("ProgramFiles", "ProgramFiles(x86)")
        if (base := os.getenv(key))
        for folder in (Path(base) / "SEGGER").glob("JLink*")
        if (folder / "JLink.exe").is_file()
        and any(f.is_file() for f in folder.glob("JLinkGDBServer*.exe"))
    ]
    if not folders:
        raise ValueError("Cannot find SEGGER J-Link and JLinkGDBServer under Program Files")

    def version(folder):
        match = re.fullmatch(r"JLink_V(\d+)([a-z]*)", folder.name, re.IGNORECASE)
        return (int(match[1]), match[2].lower()) if match else (-1, "")

    entry = jlink_entry({"segger": str(max(folders, key=version))})
    del entry["required"]
    return {"type": "stdio", **entry, "disabled": False, "timeout": 60}


def extension_update(previous, entry):
    """Refresh only a stock launch entry whose extension version changed."""
    if not isinstance(previous, dict):
        return False
    args = previous.get("args")
    if not isinstance(args, list) or len(args) != 1 or not isinstance(args[0], str):
        return False
    if previous != {**entry, "args": args}:
        return False
    old = Path(args[0])
    new = Path(entry["args"][0])
    return (
        len(old.parts) >= 5
        and old.parents[3] == new.parents[3]
        and old.parts[-3:] == new.parts[-3:]
        and re.fullmatch(r"klievan\.jlink-mcp-\d+(?:\.\d+)+(?:-[\w-]+)?", old.parts[-4]) is not None
    )


def configure(*, apply=False, auto_entry=None):
    path = settings_path()
    print("Vero MCP settings:", path)
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("Refusing linked Vero settings")
    if not path.parent.is_dir():
        raise ValueError("Open Vero Coder in VS Code first and verify the settings directory")
    before = path.read_bytes() if path.exists() else None
    config = json.loads(before) if before is not None else {}
    if not isinstance(config, dict) or not isinstance(config.get("mcpServers", {}), dict):
        raise ValueError("Invalid Vero MCP settings structure")  # noqa: TRY004
    servers = config.setdefault("mcpServers", {})
    entry = (
        {"type": "stdio", **auto_entry, "disabled": False, "timeout": 210}
        if auto_entry
        else vero_entry()
    )
    print(json.dumps({"jlink": entry}, indent=2))
    if "jlink" in servers:
        if servers["jlink"] == entry:
            print("Vero jlink already configured.")
            return
        if auto_entry or not extension_update(servers["jlink"], entry):
            raise ValueError("Existing Vero jlink settings differ. Review the entry above manually")
        print("Refresh the Klievan extension path in the existing jlink entry.")
    if not apply:
        print("Preview only. Repeat with --apply to register jlink.")
        return
    servers["jlink"] = entry
    updated = (json.dumps(config, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    if before is not None:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=path.name + ".bak-jlink-", delete=False
        ) as backup:
            backup.write(before)
        print("Settings backup:", backup.name)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        staged = Path(tmp.name)
        tmp.write(updated)
    try:
        if json.loads(staged.read_bytes()) != config:
            raise ValueError("Could not verify new Vero settings")
        if (path.read_bytes() if path.exists() else None) != before:
            raise ValueError("Vero settings changed during setup. Retry the preview")
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)
    print("Registered jlink. Reload VS Code and run check_setup in a new Vero session.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Back up and register jlink")
    try:
        configure(apply=parser.parse_args().apply)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Setup stopped: {exc}\n")
