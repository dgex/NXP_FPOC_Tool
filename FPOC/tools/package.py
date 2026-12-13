"""Assemble the portable FPOC workspace only from the reviewed file list."""

import hashlib
import json
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def package(root=ROOT):
    endpoint = "https://mcp.gw.ext.nxp.com/mcp"
    codex = tomllib.loads((root / ".codex/config.toml").read_text("utf8"))
    alternate = json.loads((root / ".mcp.json").read_text("utf8"))
    if codex != {
        "mcp_servers": {"chipdocs": {"url": endpoint, "required": False}}
    } or alternate != {"mcpServers": {"chipdocs": {"type": "http", "url": endpoint}}}:
        raise ValueError("Package from a clean checkout without personal MCP settings")
    sys.path.insert(0, str(ROOT))
    from fpoc.agents import vero_sources
    from fpoc.vendor import Components

    components = Components(root / "vendor")
    components.verify_all()
    meta = tomllib.loads((root / "pyproject.toml").read_text("utf8"))
    version = meta["project"]["version"]
    names = (root / "tools/package-files.txt").read_text("utf8").splitlines()
    mirrors = vero_sources(root)
    for path, text in mirrors.items():
        if path.read_text("utf8") != text:
            raise ValueError(f"Vero project skill differs from shared source: {path}")
    required = {
        "AGENTS.md",
        "install.py",
        "NXP-NOTICE.md",
        "vendor/files.json",
        *(f"vendor/{item}" for item in components.files),
        *(path.relative_to(root).as_posix() for path in mirrors),
    }
    if any(
        name.lower().endswith(".zip") or (name.startswith("vendor/") and name not in required)
        for name in names
    ):
        raise ValueError("Unexpected archive or unverified vendor file")
    if missing := required.difference(names):
        raise ValueError(f"Incomplete distribution: {sorted(missing)}")
    if len(names) != len(set(names)):
        raise ValueError("Duplicate package entry")
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    target = dist / f"FPOC-Workbench-{version}.zip"
    temp = target.with_suffix(".tmp")
    with zipfile.ZipFile(temp, "w") as archive:
        for name in sorted(names):
            path = root / name
            if (
                not path.is_file()
                or path.resolve() != path
                or not path.is_relative_to(root)
                or path.relative_to(root).as_posix() != name
                or set(path.parts[len(root.parts) :])
                & {".fpoc", ".local", ".venv", ".git", "output", "dist", "briefs", "__pycache__"}
            ):
                raise ValueError(f"Unexpected package file {name!r}")
            entry = zipfile.ZipInfo("FPOC-Workbench/" + name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    temp.replace(target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".zip.sha256").write_text(
        f"{digest}  {target.name}\n", encoding="ascii", newline="\n"
    )
    print(f"{len(names)} files    {digest}  {target.name}")
    return target


if __name__ == "__main__":
    package()
