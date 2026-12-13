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


def test_installer_source_validation(tmp_path):
    for file in setup.DIGESTS:
        path = tmp_path / "skills" / setup.SKILL / file
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text("changed")
    with pytest.raises(ValueError, match="Unrecognized"):
        setup.source_files(tmp_path)
    archive = tmp_path / "tampered.zip"
    archive.write_bytes(b"wrong version")
    with pytest.raises(ValueError, match="Unrecognized"):
        setup.source_files(archive)


def test_original_installer_if_available(tmp_path):
    try:
        path = setup.locate_source(None)
    except ValueError:
        pytest.skip("Supply a local Board Migrator release")
    if not path.exists():
        pytest.skip("No archive")
    data = setup.source_files(path)
    report = setup.probe(data)
    assert "mcuxpresso_listToolchains" in report["agent"]
    assert "mcp__jlink__check_setup" in report["agent"]
    for item, body in data.items():
        out = tmp_path / "skills" / setup.SKILL / item
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(body)
    assert setup.source_files(tmp_path) == data


def test_no_changes_during_preview(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/package-files.txt").touch()
    for key in list(os.environ):
        if key.startswith(("FPOC_", "MCUX_CONFIG_")) or key == "ARMGCC_DIR":
            monkeypatch.delenv(key)
    monkeypatch.setattr(os, "environ", os.environ.copy())
    monkeypatch.setattr(setup, "source_files", lambda p: {})
    monkeypatch.setattr(setup.agents, "prepare", lambda *a: 0)
    monkeypatch.setattr(setup, "probe", lambda _: {"missing": [], "build": [], "agent": []})
    monkeypatch.setattr(setup, "run", lambda *a, **kw: pytest.fail("ran a mutating command"))
    before = list(tmp_path.rglob("*"))
    assert setup.main(["--source", ".", "--configure-jlink"]) == 0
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
