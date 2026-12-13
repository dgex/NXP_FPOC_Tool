import hashlib
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

from fpoc import installer as setup

ROOT = Path(__file__).resolve().parents[1]


def test_original_installer():
    report = setup.probe(setup.source_files())
    assert "mcuxpresso_listToolchains" in report["agent"]
    assert "mcp__jlink__check_setup" in report["agent"]


def test_no_changes_during_preview(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/package-files.txt").touch()
    for key in list(os.environ):
        if key.startswith(("FPOC_", "MCUX_CONFIG_")) or key == "ARMGCC_DIR":
            monkeypatch.delenv(key)
    monkeypatch.setattr(os, "environ", os.environ.copy())
    monkeypatch.setattr(setup.agents, "prepare", lambda *a: 0)
    monkeypatch.setattr(setup, "probe", lambda _: {"missing": [], "build": [], "agent": []})
    monkeypatch.setattr(setup, "run", lambda *a, **kw: pytest.fail("ran a mutating command"))
    before = list(tmp_path.rglob("*"))
    assert setup.main(["--configure-jlink"]) == 0
    assert list(tmp_path.rglob("*")) == before


def test_codex_settings_backup_and_preservation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = Path(".codex/config.toml")
    config.parent.mkdir()
    before = b"# Keep me\n[features]\nfoo = false\n"
    config.write_bytes(before)
    entry = {
        "command": "node",
        "args": [r"C:\Test User\standalone.js"],
        "required": False,
        "env": {"JLINK_INSTALL_DIR": r"C:\SEGGER\JLink_V980"},
    }
    setup.configure_mcp(entry)
    assert next(Path(".fpoc").glob("*.bak")).read_bytes() == before
    result = config.read_bytes()
    assert result.startswith(before)
    settings = tomllib.loads(result.decode())["mcp_servers"]
    assert settings["jlink"] == entry
    assert settings["chipdocs"]["url"] == setup.CHIPDOCS
    setup.configure_mcp(entry)
    with pytest.raises(ValueError, match="differ"):
        setup.configure_mcp({**entry, "command": "other"})
    assert config.read_bytes() == result
    assert len(list(Path(".fpoc").glob("*.bak"))) == 1


def test_invalid_settings_leave_original(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = Path(".codex/config.toml")
    path.parent.mkdir()
    path.write_text("[unfinished")
    with pytest.raises(tomllib.TOMLDecodeError):
        setup.configure_mcp()
    assert path.read_text() == "[unfinished"


def test_jlink_installed_version(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(setup, "program", lambda name: name)
    monkeypatch.setattr(
        setup, "run", lambda *a, **kw: SimpleNamespace(stdout="Klievan.jlink-mcp@0.8.0\n")
    )
    for version in ("0.8.0", "0.8.01"):
        out = tmp_path / f".vscode/extensions/klievan.jlink-mcp-{version}/out/mcp/standalone.js"
        out.parent.mkdir(parents=True)
        out.touch()
    entry = setup.jlink_entry({"segger": "local"})
    assert "0.8.0" in Path(entry["args"][0]).parts[-4]
    assert entry["env"]["JLINK_INSTALL_DIR"] == "local"
    assert "0.8.01" not in entry["args"][0]


def test_non_windows_rejects_system_changes(monkeypatch):
    monkeypatch.setattr(setup, "WIN", False)
    with pytest.raises(ValueError, match="Windows"):
        setup.install_windows("node")


def test_windows_plan_only_missing(monkeypatch):
    monkeypatch.setattr(setup, "program", lambda name: name)
    report = {
        "missing": ["MCUXpresso for VS Code extension", "NXP Config Tools", "jlink MCP extension"],
        "build": ["ARM_GCC"],
    }
    assert setup.windows_plan(report) == ["mcux", "build", "config", "jlink"]
    assert not setup.windows_plan({"missing": [], "build": []})


@pytest.mark.parametrize("code", [None, 0, 9])
def test_installer_dump_must_confirm_success(monkeypatch, code):
    monkeypatch.setattr(setup, "WIN", True)
    monkeypatch.setattr(setup, "nxp_installer", lambda: "test.exe")

    def simulate(args, env):
        assert args[-1] == "MCUXpresso Configuration Tools"
        assert "ELECTRON_RUN_AS_NODE" not in env
        records = [] if code is None else [{"exitCode": code, "envUpdate": True}]
        Path(args[3]).write_text(json.dumps({"packages": records}))

    monkeypatch.setattr(setup, "run", simulate)
    if code == 0:
        assert setup.install_windows("config")
    else:
        with pytest.raises(ValueError, match="confirm"):
            setup.install_windows("config")


def test_sdk_never_overwrites(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder = Path(".local/fpoc-sdk")
    folder.mkdir(parents=True)
    (folder / "keep").write_text("mine")
    with pytest.raises(ValueError, match="untouched"):
        setup.fetch_sdk()
    assert (folder / "keep").read_text() == "mine"


def test_packager_rejects_local_launch_paths(tmp_path):
    import shutil

    shutil.copytree(ROOT / ".codex", tmp_path / ".codex")
    shutil.copy(ROOT / ".mcp.json", tmp_path)
    config = tmp_path / ".codex/config.toml"
    config.write_text('[mcp_servers.jlink]\ncommand = "local"\n')
    script = tmp_path / "tools/package.py"
    script.parent.mkdir()
    shutil.copy(ROOT / "tools/package.py", script)
    before = hashlib.sha256(config.read_bytes()).digest()
    proc = subprocess.run([sys.executable, script], cwd=tmp_path, capture_output=True, check=False)
    assert proc.returncode != 0 and b"personal MCP settings" in proc.stderr
    assert hashlib.sha256(config.read_bytes()).digest() == before
    assert not (tmp_path / "dist").exists()


def test_auto_dependency_plan_without_sdk(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    Path("tools").mkdir()
    Path("tools/package-files.txt").touch()
    monkeypatch.setattr(setup, "WIN", True)
    monkeypatch.setattr(setup, "program", lambda name: None)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(setup.agents, "prepare", lambda *args: 0)
    monkeypatch.setattr(os, "environ", {"PATH": ""})
    monkeypatch.setattr(
        setup, "probe", lambda _: {"missing": [], "build": ["ARM_GCC"], "agent": []}
    )
    monkeypatch.setattr(
        setup, "run", lambda *a, **kw: pytest.fail("preview performed installation")
    )
    assert setup.main(["--auto"]) == 0
    plan = capsys.readouterr().out
    assert "download 26.09.00" in plan and "MCUXpresso SDK Developer" in plan
    assert not Path(".local").exists() and not Path("output").exists()


def test_skills_only_does_not_start_dependency_setup(tmp_path, monkeypatch):
    import shutil

    for name in ("AGENTS.md", "CLAUDE.md"):
        shutil.copy(ROOT / name, tmp_path)
    shutil.copytree(ROOT / ".agents", tmp_path / ".agents")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(setup, "source_files", lambda: pytest.fail("tool checks happened"))
    for _ in range(2):
        assert setup.main(["--agent", "claude", "--agent-only", "--apply"]) == 0
    assert len(list(Path(".claude/skills").glob("*/SKILL.md"))) == 5
    assert not any(Path(name).exists() for name in (".venv", ".fpoc", "output", ".local"))


def test_local_uv_reuse(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    target = tmp_path / ".local/fpoc-bootstrap" / setup.BIN
    target.mkdir(parents=True)
    (target.parent / "pyvenv.cfg").touch()
    (target / setup.PY).touch()
    uv = target / ("uv.exe" if os.name == "nt" else "uv")
    uv.touch()
    uv.chmod(0o755)
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr(setup, "run", lambda *a, **kw: pytest.fail("should reuse private uv"))
    setup.ensure_uv()
    assert Path(setup.program("uv")) == uv
