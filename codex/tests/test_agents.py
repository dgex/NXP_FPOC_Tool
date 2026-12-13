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
    assert agents.prepare(profile) == 0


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
    assert (ROOT / ".agents/skills/fpoc-fit/SKILL.md").as_uri() in exported.read_text("utf8")
    exported.write_text("user edits")
    with pytest.raises(ValueError, match="differ"):
        agents.prepare("generic", skills, tmp_path / "new.md", apply=True)
    assert exported.read_text() == "user edits" and not (tmp_path / "new.md").exists()


def test_packaged_vendor_stands_alone(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FPOC_NXP_ZIP", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "empty-home")
    shutil.copytree(ROOT / "vendor", "vendor")
    bundle = installer.locate_source(None)
    assert bundle == vendor.BUNDLE.resolve()
    assert installer.source_files(bundle)["scripts/installer.py"]
    assert nxp.settings()["archive"] == str(bundle)
    assert nxp.device_pin("FRDM-MCXN947", "P1_8")["ball"] == "A1"
    info = nxp.setup(bundle, None)
    assert info["devices"] == 379 and info["configagent_boards"] == 39
    assert "archive" not in json.loads(nxp.SETTINGS.read_text())
    (tmp_path / "vendor/LICENSE.txt").write_text("changed")
    with pytest.raises(ValueError, match="notice"):
        installer.locate_source(None)
    bundle.write_bytes(b"unexpected source")
    with pytest.raises(ValueError, match="Unrecognized"):
        nxp.device_pin("FRDM-MCXN947", "P1_8")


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
