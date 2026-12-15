"""One project per folder, backed by the installed workbench."""

import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from .agents import SKILLS, skill_root
from .catalog import NAME, inside

ENGINE = Path(__file__).resolve().parents[1]
MARKER = Path(".fpoc/workspace.json")
FOLDERS = (
    "hardware/board",
    "hardware/display",
    "hardware/extensions",
    "hardware/wiring",
    "documents/reference-manual",
    "documents/datasheets",
    "documents/errata",
    "documents/application-notes",
    "build",
    "logs",
)
START = "<!-- fpoc:start -->"
END = "<!-- fpoc:end -->"


def active():
    if not MARKER.exists():
        return None
    if MARKER.resolve() != Path.cwd() / MARKER:
        raise ValueError("Expected local workspace metadata")
    name = json.loads(MARKER.read_text("utf8"))["name"]
    if not re.fullmatch(NAME, name):
        raise ValueError("Invalid workspace name")
    return name


def scaffold(name, parent):
    if not re.fullmatch(NAME, name.lower()) or not name.isascii():
        raise ValueError("Use a short project name with letters, digits, '-' or '_'")
    parent = parent.expanduser().resolve()
    if any((base / MARKER).exists() for base in (parent, *parent.parents)):
        raise ValueError("Choose a location outside an existing project")
    if os.getenv("FPOC_SDK") and parent.is_relative_to(Path(os.environ["FPOC_SDK"]).resolve()):
        raise ValueError("Choose a location outside the SDK")
    parent.mkdir(parents=True, exist_ok=True)
    dest = inside(parent, name)
    if dest.exists():
        raise ValueError(f"{dest} already exists")
    with tempfile.TemporaryDirectory(dir=parent) as temp:
        root = Path(temp) / name
        for folder in (*FOLDERS, ".fpoc"):
            (root / folder).mkdir(parents=True)
        marker = {"name": name.lower(), "engine": str(ENGINE)}
        (root / MARKER).write_text(json.dumps(marker, indent=2) + "\n", "utf8")
        shutil.copyfile(ENGINE / "run.py", root / "run.py")
        rules = (ENGINE / "fpoc/workspace.md").read_text("utf8").replace("PROJECT_ID", name.lower())
        (root / "AGENTS.md").write_text(rules, "utf8")
        for name_of_skill in SKILLS:
            source = skill_root(ENGINE) / name_of_skill / "SKILL.md"
            relative = Path(os.path.relpath(source, ENGINE))
            header = source.read_text("utf8").split("\n---\n", 1)[0]
            pointer = (
                f"{header}\n---\n\nRead AGENTS.md in the project root. Follow "
                f"`{relative.as_posix()}` under the engine path in .fpoc/workspace.json. "
                "Use the single-project commands in AGENTS.md.\n"
            )
            for client in (".agents", ".verorules", ".claude"):
                skill = root / client / "skills" / name_of_skill / "SKILL.md"
                skill.parent.mkdir(parents=True)
                skill.write_text(pointer, "utf8")
        for file in ("CLAUDE.md", "GEMINI.md", ".github/copilot-instructions.md"):
            (root / file).parent.mkdir(exist_ok=True)
            (root / file).write_text("Read and follow AGENTS.md in this project root.\n", "utf8")
        (root / ".gitignore").write_text(
            ".fpoc/*\n!.fpoc/workspace.json\nbuild/\nlogs/\ndebug/\nchecks/\nhardware/\ndocuments/\n"
            "sdk.json\nevidence/\n*.zip\n",
            "utf8",
        )
        (root / "hardware.yaml").write_text(
            "device: {}\nboard: {}\nextensions: []\ndisplay: {}\nconnections: []\n"
            "documentation:\n  mode: local-preferred\n  shared: []\n",
            "utf8",
        )
        (root / "PROJECT.md").write_text(
            f"# {name}\n\n{START}\nAwaiting SDK and target selection.\n{END}\n\n"
            "## Decisions\n\n## Open questions\n",
            "utf8",
        )
        root.rename(dest)
    return {
        "project": str(dest),
        "name": name.lower(),
        "next": "Open this folder and read AGENTS.md",
    }


def refresh(root, brief, state):
    if not (root / MARKER).is_file():
        return
    path = inside(root, "PROJECT.md")
    if not path.exists():
        return
    body = path.read_text("utf8")
    before, start, tail = body.partition(START)
    _, end, after = tail.partition(END)
    if not start or not end:
        return
    lines = [brief.goal, "", f"SDK {brief.sdk} · Build {state['build']}"]
    lines.extend(f"- {t.role} · {t.board} · {t.config}" for t in brief.targets)
    if "bench" in state:
        lines.append(f"- Bench {state['bench']}")
    updated = before + START + "\n" + "\n".join(lines) + "\n" + END + after
    if updated != body:
        with tempfile.TemporaryDirectory(dir=root) as temp:
            staged = Path(temp) / path.name
            staged.write_text(updated, "utf8")
            staged.replace(path)
