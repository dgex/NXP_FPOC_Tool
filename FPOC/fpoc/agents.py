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
VERO_PROJECT = Path(".verorules/skills")


def skill_root(root):
    if root.name == "scripts" and root.parent.name == "nxp-fpoc":
        return root.parent.parent
    return root / ".agents/skills"


def vero_sources(root):
    """Derive project skill files from the shared source and validate the Vero names."""
    outputs = {}
    for name in SKILLS:
        path = skill_root(root) / name / "SKILL.md"
        text = path.read_text("utf8")
        header, sep, body = text.partition("\n---\n")
        if (
            not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", name)
            or not sep
            or not body.strip()
            or not header.startswith("---\n")
            or f"name: {name}" not in header.splitlines()
            or not re.search(r"^description: [^\s].*$", header, re.MULTILINE)
        ):
            raise ValueError(f"Invalid Vero skill front matter: {path}")
        outputs[root / VERO_PROJECT / name / "SKILL.md"] = text
    return outputs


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
        target, hash_, fragment = target.partition("#")
        path = (source.parent / target).resolve()
        if not path.is_relative_to(workspace) or not path.is_file():
            raise ValueError(f"Unresolved instruction link: {match[1]}")
        return "](" + path.as_uri() + hash_ + fragment + ")"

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
    files = [skill_root(root) / name / "SKILL.md" for name in SKILLS]
    for source in (root / "AGENTS.md", entry, *files):
        if not source.is_file() or source.resolve() != source:
            raise ValueError(f"Incomplete FPOC workspace: {source.name}")
    if skill_root(root) == root.parent.parent and not skills_dir and not instructions_file:
        print(f"Agent: {profile}   Installed skills: {skill_root(root)}")
        return 0
    if profile == "claude" and not skills_dir:
        skills_dir = root / ".claude/skills"
    location = skills_dir or entry.relative_to(root)
    if profile == "vero":
        location = skills_dir or VERO_PROJECT
    print(f"Agent: {profile}   Instructions: {location}   Skills: {len(files)}")
    if profile == "generic":
        print(
            "If the agent does not load AGENTS.md, attach that file or use its project instructions field."
        )
    outputs = {}
    if profile == "vero" and (
        not skills_dir or skills_dir.expanduser().absolute() == root / VERO_PROJECT
    ):
        outputs.update(vero_sources(root))
    elif profile == "claude" and skills_dir == root / ".claude/skills":
        for source in files:
            outputs[skills_dir / source.parent.name / "SKILL.md"] = source.read_text("utf8")
    elif skills_dir:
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
        if dest.is_symlink() or dest.parent.is_symlink() or dest.parent.parent.is_symlink():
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
    if profile == "vero":
        if not new:
            print("All five Vero skills are present and current.")
        elif apply:
            print("Vero skill export complete. Reload the workspace in Vero Coder.")
        else:
            print("Preview only. Add --apply to write missing files.")
    return len(new)
