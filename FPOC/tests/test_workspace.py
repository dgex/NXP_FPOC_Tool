import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from fpoc import library, workspace
from fpoc.project import fingerprint


def test_single_project(tmp_path, sdk):
    board = sdk / "examples/_boards/evkbmimxrt1060"
    board.mkdir(parents=True)
    (board / "board.h").write_text('#define BOARD_NAME "MIMXRT1060-EVKB"\n')
    example = sdk / "examples/demo_apps/hello_world"
    example.mkdir(parents=True)
    (example / "example.yml").write_text("hello_world:\n  boards:\n    evkbmimxrt1060: []\n")
    (example / "CMakeLists.txt").touch()
    parent = tmp_path / "my projects"
    root = parent / "RT-Boot"
    engine = workspace.ENGINE
    env = dict(os.environ, FPOC_SDK=str(tmp_path / "unrelated"), PYTHONPATH=str(engine))

    def run(*args, ok=True):
        result = subprocess.run(
            [sys.executable, "-m", "fpoc.cli", *args],
            check=False,
            cwd=root if root.exists() else engine,
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )
        if ok:
            assert result.returncode == 0, result.stderr
            return json.loads(result.stdout)
        assert result.returncode != 0
        return result.stderr

    assert run("new", root.name, "--parent", parent)["project"] == str(root)
    assert "already exists" in run("new", root.name, ok=False)
    assert "outside" in run("new", "child", "--parent", root, ok=False)
    assert "Use name" in run("init", engine / "examples/mcx-uart.json", "--sdk", sdk, ok=False)
    brief = engine / "examples/rt-boot.json"
    plan = root / ".fpoc/plan.json"
    plan.write_bytes(brief.read_bytes())
    (root / "firmware").mkdir()
    assert "already exists" in run("init", plan, "--sdk", sdk, ok=False)
    assert not (root / "sdk.json").exists()
    (root / "firmware").rmdir()
    run("init", plan, "--sdk", sdk)
    assert (root / "firmware/evk/main.c").exists()
    assert not (root / "output").exists()
    assert not run("check")["blocked"]
    assert run("index")["indexed"] == 1
    assert run("find", "evkbmimxrt1060")["total"] == 1
    assert run("cite", "sdk", "examples/demo_apps/hello_world/example.yml", "hello")["matches"]
    assert "belongs" in run("status", "different", ok=False)
    assert "belongs" in run("index", "--project", "different", ok=False)
    assert "already exists" in run("init", plan, "--sdk", sdk, ok=False)
    notes = root / "PROJECT.md"
    notes.write_text(notes.read_text() + "Keep my note\n")
    assert run("status")["project"] == "rt-boot"
    assert "Keep my note" in notes.read_text() and "evkbmimxrt1060" in notes.read_text()
    assert run("replay", engine / "examples/rt-boot-replay.jsonl")["kind"] == "replay"
    before = fingerprint(root)
    (root / "hardware.yaml").write_text("board: {revision: C}\n")
    assert fingerprint(root) != before
    if os.name != "nt":
        tools = tmp_path / "tools"
        tools.mkdir()
        for name, script in {
            "west": 'while [ "$1" != "-d" ]; do shift; done\nmkdir -p "$2"\ntouch "$2/app.elf"',
            "arm-none-eabi-gcc": "echo compiler",
        }.items():
            path = tools / name
            path.write_text("#!/bin/sh\n" + script + "\n")
            path.chmod(0o755)
        env["FPOC_WEST_BIN"] = str(tools)
        assert "evk" in run("build")["images"]
        assert (root / "logs/evk.log").exists()
        assert run("status")["build"] == "current"


def test_scoped_references(tmp_path, monkeypatch):
    monkeypatch.delenv("FPOC_SDK", raising=False)
    shared = tmp_path / "shared"
    shared.mkdir()
    (shared / "manual.txt").write_text("reset signal")
    (shared / "other.txt").write_text("reset unrelated")
    monkeypatch.setenv("FPOC_DOCS", str(shared))
    first = Path(workspace.scaffold("first", tmp_path)["project"])
    second = Path(workspace.scaffold("second", tmp_path)["project"])
    monkeypatch.chdir(first)
    Path("hardware/display/pins.txt").write_text("RESET on connector")
    Path("hardware.yaml").write_text("documentation:\n  shared: [manual.txt]\n")
    assert [hit["path"] for hit in library.search("reset", 5)["matches"]] == [
        "hardware/display/pins.txt",
        "shared/manual.txt",
    ]
    Path("hardware.yaml").write_text("documentation:\n  shared: [../other.txt]\n")
    with pytest.raises(ValueError, match="Invalid relative"):
        library.references()
    monkeypatch.chdir(second)
    assert not library.search("reset", 5)["matches"]
