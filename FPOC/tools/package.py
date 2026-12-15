"""Assemble the portable FPOC workspace only from the reviewed file list."""

import hashlib
import json
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def package(root=ROOT, *, dist=None):
    endpoint = "https://mcp.gw.ext.nxp.com/mcp"
    codex = tomllib.loads((root / ".codex/config.toml").read_text("utf8"))
    alternate = json.loads((root / ".mcp.json").read_text("utf8"))
    if codex != {
        "mcp_servers": {"chipdocs": {"url": endpoint, "required": False}}
    } or alternate != {"mcpServers": {"chipdocs": {"type": "http", "url": endpoint}}}:
        raise ValueError("Package from a clean checkout without personal MCP settings")
    sys.path.insert(0, str(ROOT))
    from fpoc.agents import SKILLS, vero_sources
    from fpoc.vendor import Components, skill_resource

    components = Components(root / "vendor")
    components.verify_all()
    meta = tomllib.loads((root / "pyproject.toml").read_text("utf8"))
    version = meta["project"]["version"]
    names = (root / "tools/package-files.txt").read_text("utf8").splitlines()
    mirrors = vero_sources(root)
    for path, text in mirrors.items():
        if path.read_text("utf8") != text:
            raise ValueError(f"Vero project skill differs from shared source: {path}")
    for skill in SKILLS:
        relative = Path("skills") / skill / "SKILL.md"
        source = (root / relative).read_text("utf8")
        if source != (root / ".agents" / relative).read_text("utf8"):
            raise ValueError(f"Stale workspace mirror: {relative}")
        if f'  version: "{version}"' not in source.split("\n---\n")[0]:
            raise ValueError(f"Stale skill version: {relative}")
    required = {
        *(f".agents/skills/{skill}/SKILL.md" for skill in SKILLS),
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
    dist = dist or root / "dist"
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
            engine = "skills/nxp-fpoc/scripts/"
            if name.startswith(".verorules/") or name.endswith("/agents/openai.yaml"):
                continue
            data = path.read_bytes()
            if name.startswith(".agents/skills/"):
                destinations = [name.removeprefix(".agents/")]
            else:
                destinations = [engine + name]
                if name.startswith("vendor/"):
                    destinations = ["skills/" + skill_resource(name.removeprefix("vendor/"))]
                if name == "docs/WORKSPACES.md":
                    destinations.append("skills/nxp-fpoc/references/WORKSPACES.md")
                if name.startswith("docs/") or name in (
                    "README.md",
                    "START-HERE.md",
                    "NXP-NOTICE.md",
                ):
                    destinations.append(name)
                if name in (
                    "vendor/LICENSE.txt",
                    "vendor/LICENSE_ADDENDUM.txt",
                    "vendor/SBOM-board-migrator.spdx.json",
                ):
                    destinations.append(path.name)
            for dest in destinations:
                content = data
                if dest.endswith(".md") and not dest.startswith("skills/"):
                    content = (
                        data.replace(b"](vendor/", b"](skills/nxp-fpoc/scripts/vendor/")
                        .replace(b"](../vendor/", b"](../skills/nxp-fpoc/scripts/vendor/")
                        .replace(b"](.agents/skills/", b"](skills/")
                    )
                elif dest.startswith(engine) and dest.endswith(".md") and "/vendor/" not in dest:
                    content = (
                        data.replace(b"`.agents/skills/", b"`../../")
                        .replace(b"](.agents/skills/", b"](../../")
                        .replace(b"under .agents/skills/", b"under ../../")
                    )
                if dest == "README.md":
                    for prefix in (
                        "fpoc/",
                        "examples/",
                        "install.py",
                        "run.py",
                        "pyproject.toml",
                        ".mcp.json",
                        ".codex/",
                    ):
                        content = content.replace(
                            f"]({prefix}".encode(), f"]({engine}{prefix}".encode()
                        )
                if dest == "skills/nxp-fpoc/references/WORKSPACES.md":
                    content = data.replace(
                        b"](INSTALL.md)", b"](../scripts/docs/INSTALL.md)"
                    ).replace(b"](NXP.md", b"](../scripts/docs/NXP.md")
                entry = zipfile.ZipInfo(dest)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED)
        count = len(archive.filelist)
        if len(set(archive.namelist())) != count:
            raise ValueError("Duplicate installed resource")
    temp.replace(target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".zip.sha256").write_text(
        f"{digest}  {target.name}\n", encoding="ascii", newline="\n"
    )
    print(f"{count} files    {digest}  {target.name}")
    return target


if __name__ == "__main__":
    package()
