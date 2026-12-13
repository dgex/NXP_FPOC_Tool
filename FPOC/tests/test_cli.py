"""Exercise the firmware CLI without a real SDK, an agent client or a board."""

import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from fpoc.cli import cli

ROOT = Path(__file__).resolve().parents[1]


def test_workspace_config():
    codex = tomllib.loads((ROOT / ".codex/config.toml").read_text("utf8"))["mcp_servers"]
    alternate = json.loads((ROOT / ".mcp.json").read_text("utf8"))["mcpServers"]
    url = "https://mcp.gw.ext.nxp.com/mcp"
    # Only ChipDocs has a shared endpoint. The two extensions are host-specific.
    for config in (codex, alternate):
        assert config["chipdocs"]["url"] == url
        assert config.keys() <= {"chipdocs", "mcuxpresso-tools", "jlink"}
    assert "serve" not in cli.commands
    assert "mcp" not in {
        p["name"] for p in tomllib.loads((ROOT / "uv.lock").read_text())["package"]
    }


def test_local_workflow(tmp_path, sdk):
    shutil.copytree(ROOT / "examples", tmp_path / "examples")
    examples = sdk / "examples"
    board = examples / "_boards/evkbmimxrt1060"
    board.mkdir(parents=True)
    (board / "board.h").write_text('#define BOARD_NAME "MIMXRT1060-EVKB"\n')
    seed = examples / "demo_apps/hello_world"
    seed.mkdir(parents=True)
    (seed / "example.yml").write_text("hello_world:\n  boards:\n    evkbmimxrt1060: []\n")
    (seed / "CMakeLists.txt").touch()
    (examples / "example.yml").write_text("hello:\n  boards:\n    myboard: []\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("FPOC_", "MCUX_CONFIG_"))}
    env["PYTHONPATH"] = str(ROOT)

    def run(*args, ok=True):
        result = subprocess.run(
            [sys.executable, "-m", "fpoc.cli", *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=tmp_path,
            env=env,
        )
        if ok:
            assert result.returncode == 0, result.stderr
            return json.loads(result.stdout)
        assert result.returncode != 0
        return result

    assert run("configure", "--sdk", str(sdk))["indexed"] == 2
    assert run("doctor")["sdk"] == "26.09.00"
    assert run("find", "myboard")["total"] == 1
    assert run("cite", "sdk", "examples/example.yml", "hello")["matches"][0]["line"] == 1
    brief = "examples/rt-boot.json"
    assert json.loads(run("check", "examples/mcx-uart.json", ok=False).stdout)["blocked"]
    assert not run("check", brief)["blocked"]
    assert "--sdk" in run("init", brief, ok=False).stderr
    assert "https://mcuxpresso.nxp.com/" in run("init", brief, "--sdk", "missing", ok=False).stderr
    assert not (tmp_path / "output/rt-boot").exists()
    result = run("init", brief, "--sdk", str(sdk.parent))
    assert result["sdk"] == str(sdk.parent)
    root = tmp_path / "output/rt-boot"
    assert not (root / "sdk").exists()
    reference = root / "sdk.json"
    previous = reference.read_bytes()
    assert json.loads(previous)["workspace"] == str(sdk.parent)
    (sdk / "MCUX_VERSION").write_text("CURRENT_YEAR=25\nVERSION_MAJOR=09\nVERSION_MINOR=00\n")
    assert "--replace" in run("check", "output/rt-boot/brief.json", ok=False).stderr
    assert (
        "requires SDK"
        in run("attach-sdk", "rt-boot", "--sdk", str(sdk), "--replace", ok=False).stderr
    )
    assert reference.read_bytes() == previous
    (sdk / "MCUX_VERSION").write_text("CURRENT_YEAR=26\nVERSION_MAJOR=09\nVERSION_MINOR=00\n")
    moved = sdk.parent.rename(tmp_path / "moved sdk")
    assert "attach-sdk" in run("build", "rt-boot", ok=False).stderr
    run("attach-sdk", "rt-boot", "--sdk", str(moved), "--replace")
    assert not run("check", "output/rt-boot/brief.json")["blocked"]
    assert run("index", "--project", "rt-boot")["indexed"] == 2
    assert run("find", "myboard", "--project", "rt-boot")["total"] == 1
    assert run("cite", "sdk", "examples/example.yml", "hello", "--project", "rt-boot")["matches"]
    assert "already exists" in run("attach-sdk", "rt-boot", "--sdk", str(moved), ok=False).stderr
    assert run("status", "rt-boot")["bench"] == "pending"
    assert "already exists" in run("init", brief, "--sdk", str(moved), ok=False).stderr
