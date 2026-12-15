"""Exercise a user install without the repository or the rest of the ZIP."""

import json
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import yaml

from fpoc.agents import SKILLS
from tools.package import ROOT, package


def test_user_skills_only(tmp_path):
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    home = tmp_path / "user home" / ".copilot"
    with zipfile.ZipFile(package(dist=tmp_path / "dist")) as archive:
        for name in archive.namelist():
            if name.startswith("skills/"):
                archive.extract(name, home)
    skills = home / "skills"
    assert set(skills.rglob("SKILL.md")) == {skills / name / "SKILL.md" for name in SKILLS}
    for name in SKILLS:
        folder = skills / name
        meta = yaml.safe_load((folder / "SKILL.md").read_text().split("---", 2)[1])
        assert list(meta) == [
            "name",
            "description",
            "license",
            "compatibility",
            "metadata",
            "allowed-tools",
        ]
        assert meta["name"] == name and meta["metadata"]["version"] == version
        assert (folder / "scripts").is_dir() and (folder / "references").is_dir()

    engine = skills / "nxp-fpoc/scripts"

    def run(*args):
        return subprocess.check_output([sys.executable, "-B", *args], cwd=engine, text=True)

    for profile in ("copilot", "claude", "codex", "vero", "gemini", "generic"):
        run("install.py", "--agent", profile, "--agent-only", "--apply")
    run("install.py", "--guide", "rules")
    result = json.loads(run("-m", "fpoc.cli", "nxp"))
    assert result["verified_files"] == len(json.loads((engine / "vendor/files.json").read_text()))
    run("-m", "fpoc.cli", "new", "Demo", "--parent", str(tmp_path))
    project = tmp_path / "Demo"
    assert Path(json.loads((project / ".fpoc/workspace.json").read_text())["engine"]) == engine
    for name in SKILLS:
        pointer = (project / ".agents/skills" / name / "SKILL.md").read_text()
        assert (engine / pointer.split("`")[1]).resolve() == skills / name / "SKILL.md"
