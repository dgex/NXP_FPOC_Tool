"""Shared workspace instructions and optional exports for external agent clients."""

import re
from pathlib import Path

PROFILES = {
    "generic": "AGENTS.md",
    "vero": "AGENTS.md",
    "copilot": ".github/copilot-instructions.md",
    "claude": "CLAUDE.md",
    "gemini": "GEMINI.md",
    "codex": "AGENTS.md",
}
SKILLS = ("nxp-fpoc", "fpoc-installer", "fpoc-fit", "fpoc-firmware", "fpoc-debug")


def external_text(workspace, source):
    """Preserve SKILL.md front matter and resolve links outside an exported folder."""
    body = source.read_text("utf8")
    header = ""
    if body.startswith("---\n"):
        header, body = body.split("\n---\n", 1)
        header += "\n---\n\n"

    def link(match):
        target = match[1]
        if "://" in target or target.startswith("#"):
            return match[0]
        path = (source.parent / target).resolve()
        if not path.is_relative_to(workspace) or not path.is_file():
            raise ValueError(f"Unresolved instruction link: {target}")
        return "](" + path.as_uri() + ")"

    body = re.sub(r"\]\(([^)]+)\)", link, body)
    return (
        header
        + (
            f"FPOC workspace: `{workspace.as_posix()}`. Run the commands there. "
            "Resolve relative project and skill paths from this workspace.\n\n"
        )
        + body.lstrip()
    )


def prepare(profile, skills_dir=None, instructions_file=None, *, apply=False):
    root = Path.cwd()
    entry = root / PROFILES[profile]
    files = [root / ".agents/skills" / name / "SKILL.md" for name in SKILLS]
    for source in (root / "AGENTS.md", entry, *files):
        if not source.is_file() or not source.resolve().is_relative_to(root):
            raise ValueError(f"Incomplete FPOC workspace: {source.name}")
    print(f"Agent: {profile}   Instructions: {entry.relative_to(root)}   Skills: {len(files)}")
    if profile in ("generic", "vero"):
        print(
            "If the agent does not load AGENTS.md, attach that file or use its project instructions field."
        )
    outputs = {}
    if skills_dir:
        for source in files:
            dest = skills_dir.expanduser().absolute() / source.parent.name / "SKILL.md"
            outputs[dest] = external_text(root, source)
    if instructions_file:
        dest = instructions_file.expanduser().absolute()
        if dest in outputs:
            raise ValueError("Separate the instructions file from skill exports")
        outputs[dest] = external_text(root, root / "AGENTS.md")
    new = {}
    for dest, content in outputs.items():
        if dest.is_symlink() or dest.parent.is_symlink():
            raise ValueError(f"Refusing a linked destination: {dest}")
        if dest.exists():
            if not dest.is_file() or dest.read_text("utf8") != content:
                raise ValueError(f"Existing instructions differ. Choose a new destination: {dest}")
            continue
        print("Export:", dest)
        new[dest] = content
    if apply:
        for dest, content in new.items():
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("x", encoding="utf8", newline="\n") as stream:
                stream.write(content)
    return len(new)
