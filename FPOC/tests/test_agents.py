import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from fpoc import agents, installer, nxp, vendor

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("profile", list(agents.PROFILES))
def test_workspace_profiles(profile, monkeypatch):
    monkeypatch.chdir(ROOT)
    assert agents.prepare(profile) in ((0, 5) if profile == "claude" else (0,))


def test_agent_export_and_conflict(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    skills = tmp_path / "client with spaces" / "skills"
    instructions = tmp_path / "assistant.md"
    assert agents.prepare("vero", skills, instructions) == 6
    assert not skills.exists() and not instructions.exists()
    assert agents.prepare("vero", skills, instructions, apply=True) == 6
    assert agents.prepare("vero", skills, instructions, apply=True) == 0
    assert ROOT.as_posix() in instructions.read_text("utf8")
    assert len(list(skills.glob("*/SKILL.md"))) == 5
    exported = skills / "nxp-fpoc/SKILL.md"
    assert exported.read_text("utf8").startswith("---\nname: nxp-fpoc")
    assert "../" not in exported.read_text("utf8")
    assert "the fpoc-fit skill" in exported.read_text("utf8")
    exported.write_text("user edits")
    with pytest.raises(ValueError, match="differ"):
        agents.prepare("generic", skills, tmp_path / "new.md", apply=True)
    assert exported.read_text() == "user edits" and not (tmp_path / "new.md").exists()


def test_packaged_vendor_stands_alone(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FPOC_NXP_ZIP", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "empty-home")
    shutil.copytree(ROOT / "vendor", "vendor")
    monkeypatch.setattr(vendor, "ROOT", tmp_path / "vendor")
    assert installer.source_files()["scripts/installer.py"]
    assert not list(Path("vendor").rglob("*.zip"))
    assert nxp.device_pin("FRDM-MCXN947", "P1_8")["ball"] == "A1"
    info = nxp.setup()
    assert info["devices"] == 375 and info["configagent_boards"] == 39
    assert info["configagent_templates"] == 33
    for name, fn in [
        ("LICENSE.txt", nxp.setup),
        ("installer/scripts/installer.py", installer.source_files),
        (
            "pin-clock-config/data/devices/MCXN947VDFT.json",
            lambda: nxp.device_pin("FRDM-MCXN947", "P1_8"),
        ),
        ("files.json", nxp.setup),
    ]:
        (Path("vendor") / name).write_text("changed")
        with pytest.raises(ValueError, match="NXP"):
            fn()


def test_json_client_configuration(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = Path(".mcp.json")
    before = b'{"other":1,"mcpServers":{"custom":{"command":"example"}}}'
    path.write_bytes(before)
    entry = {"command": "node", "args": ["extension.js"], "required": False}
    installer.configure_json(entry)
    assert next(Path(".fpoc").glob("*.bak")).read_bytes() == before
    saved = json.loads(path.read_bytes())
    assert saved["other"] == 1
    servers = saved["mcpServers"]
    assert servers["custom"] == {"command": "example"}
    assert servers["chipdocs"]["url"] == installer.CHIPDOCS
    assert servers["jlink"] == {"command": "node", "type": "stdio", "args": ["extension.js"]}
    installer.configure_json(entry)
    with pytest.raises(ValueError, match="differ"):
        installer.configure_json({**entry, "args": ["changed"]})
    assert json.loads(path.read_bytes()) == saved
    assert not Path(".codex").exists()


def test_independent_agent_entrypoint(tmp_path):
    args = [sys.executable, "-B", str(ROOT / "install.py"), "--agent", "generic", "--agent-only"]
    output = tmp_path / "custom-agent/skills"
    result = subprocess.run(
        [*args, "--skills-dir", str(output), "--apply"],
        cwd=tmp_path,
        env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"},
        check=True,
        text=True,
        capture_output=True,
    )
    assert "Skills: 5" in result.stdout
    assert (output / "fpoc-installer/SKILL.md").is_file()


def test_vero_project_exact_skill_format(tmp_path, monkeypatch):
    import re

    import yaml

    expected = agents.vero_sources(ROOT)
    assert len(expected) == 5
    for path, body in expected.items():
        assert path.read_text("utf8") == body
        preamble, header, instructions = body.split("---", 2)
        assert not preamble and instructions.strip()
        meta = yaml.safe_load(header)
        assert re.fullmatch(r"[a-z]+(?:-[a-z]+)*", meta["name"])
        assert meta["name"] == path.parent.name
        assert meta["description"].strip()
        # Vero format: ASCII only, a "when to use" trigger, and no links that
        # leave the skill folder (they break in the global ~/.vero/skills copy).
        assert body.isascii()
        assert "Use " in meta["description"]
        for target in re.findall(r"\]\(([^)]+)\)", body):
            assert "://" in target or not target.startswith(("..", "/"))
            assert "://" in target or (path.parent / target.split("#")[0]).is_file()
    monkeypatch.chdir(tmp_path)
    shutil.copytree(ROOT / ".agents", ".agents")
    shutil.copy(ROOT / "AGENTS.md", ".")
    assert agents.prepare("vero") == 5
    assert not agents.VERO_PROJECT.exists()
    assert agents.prepare("vero", apply=True) == 5
    dest = agents.VERO_PROJECT / "nxp-fpoc/SKILL.md"
    dest.unlink()
    assert agents.prepare("vero", apply=True) == 1
    assert agents.prepare("vero", apply=True) == 0
    dest.write_text("custom")
    with pytest.raises(ValueError, match="differ"):
        agents.prepare("vero", apply=True)
    assert dest.read_text() == "custom"


def test_vero_global_cli_isolated_home(tmp_path):
    env = {**os.environ, "HOME": str(tmp_path), "USERPROFILE": str(tmp_path)}
    args = [
        sys.executable,
        "-B",
        str(ROOT / "install.py"),
        "--agent",
        "vero",
        "--agent-only",
        "--global-skills",
    ]
    dest = tmp_path / ".vero/skills"
    subprocess.run(args, env=env, cwd=tmp_path, check=True, capture_output=True)
    assert not dest.exists()
    for _ in range(2):
        subprocess.run([*args, "--apply"], env=env, cwd=tmp_path, check=True, capture_output=True)
    assert {f.parent.name for f in dest.glob("*/SKILL.md")} == set(agents.SKILLS)
    assert ROOT.as_posix() in (dest / "fpoc-installer/SKILL.md").read_text("utf8")
    assert not (tmp_path / ".verorules").exists()
    invalid = subprocess.run(
        [
            sys.executable,
            "-B",
            str(ROOT / "install.py"),
            "--agent",
            "generic",
            "--global-skills",
            "--apply",
        ],
        env=env,
        cwd=tmp_path,
        check=False,
        capture_output=True,
    )
    assert invalid.returncode == 2
