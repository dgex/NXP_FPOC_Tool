import io
import json
import plistlib
import subprocess
from pathlib import Path

import pytest

from fpoc import build, installer, probe_mcp, probes, vero_jlink

MCU = ("1fc9:0143", "MCU-LINK FRDM-MCXN947 (r0E7) CMSIS-DAP V3.165", "USB123")
SEGGER = ("1366:0105", "J-Link", "123456")


@pytest.fixture(autouse=True)
def fake_usb(monkeypatch):
    for var in ("FPOC_PROBE_SERIAL", "OPENOCD_TARGET", "FPOC_MCULINK_BACKEND"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(probes, "inventory", lambda: [MCU])
    monkeypatch.setattr(probes.shutil, "which", lambda name: name)
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("unexpected subprocess"))


def test_host_usb(tmp_path, monkeypatch):
    for key, val in zip(
        ("idVendor", "idProduct", "product", "serial"), ("1fc9", "0143", *MCU[1:]), strict=True
    ):
        (tmp_path / key).write_text(val)
    assert MCU in list(probes.linux_usb(tmp_path.parent))
    row = {"PNPDeviceID": r"USB\VID_1FC9&PID_0143\USB123", "Name": "USB Composite Device"}
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **kw: json.dumps(row))
    assert list(probes.windows_usb()) == [(MCU[0], row["Name"], MCU[2])]
    mac = [
        {
            "idVendor": 0x1FC9,
            "idProduct": 0x143,
            "USB Product Name": MCU[1],
            "USB Serial Number": MCU[2],
        }
    ]
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **kw: plistlib.dumps(mac))
    assert list(probes.mac_usb()) == [MCU]


def test_selection(monkeypatch):
    assert probes.detect()["selected"]["backend"] == "linkserver"
    monkeypatch.setattr(probes.shutil, "which", lambda _: None)
    assert "LinkServer" in probes.detect()["missing"]
    monkeypatch.setenv("OPENOCD_TARGET", "target/example.cfg")
    assert probes.detect()["selected"]["interface"] == "interface/cmsis-dap.cfg"
    monkeypatch.setattr(probes, "inventory", lambda: [MCU, SEGGER])
    assert probes.detect()["status"] == "ambiguous"
    assert probes.detect("unknown")["status"] == "not_found"
    assert probes.detect("USB123")["selected"]["probe"] == "MCU-Link CMSIS-DAP"
    assert probes.detect("123456")["status"] == "blocked"
    monkeypatch.setattr(probes, "inventory", lambda: [("1234:5678", "USB Storage", "")])
    assert probes.detect()["selected"] is None


@pytest.mark.parametrize(
    ("row", "backend"),
    [
        (SEGGER, "jlink"),
        (("0483:374b", "ST-LINK", "A"), "openocd"),
        (("1234:0001", "DAPLink", "B"), "openocd"),
        (("1d50:6018", "Black Magic Probe", "C"), "blackmagic"),
    ],
)
def test_dispatch(row, backend, monkeypatch):
    monkeypatch.setattr(probes, "inventory", lambda: [row])
    monkeypatch.setenv("OPENOCD_TARGET", "target/board.cfg")
    monkeypatch.setenv("BMP_SERIAL_PORT", "COM2")
    monkeypatch.setattr(
        vero_jlink, "jlink_entry", lambda _: {"command": "node", "args": ["server"]}
    )

    def launch(args, env, check):
        assert args == ["node", "server"] and env["PROBE_TYPE"] == backend
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", launch)
    monkeypatch.chdir(Path.cwd())
    assert probe_mcp.main() == 0


def test_mcp_protocol():
    stream = io.StringIO()
    for i, method in enumerate(["initialize", "tools/list", "tools/call"]):
        print(
            json.dumps(
                {"jsonrpc": "2.0", "id": i, "method": method, "params": {"name": "check_setup"}}
            ),
            file=stream,
        )
    output = io.StringIO()
    probe_mcp.serve(stream.getvalue().splitlines(), output)
    init, tools, check = [json.loads(line)["result"] for line in output.getvalue().splitlines()]
    assert init["serverInfo"]["name"] == "fpoc-linkserver"
    assert "flash" in {tool["name"] for tool in tools["tools"]}
    assert "USB123" in check["content"][0]["text"]


def test_runner_binding_and_flash(tmp_path, monkeypatch):
    (tmp_path / "brief.json").write_bytes(Path("examples/mcx-checked.json").read_bytes())
    (tmp_path / "runners.yaml").write_text("""args:
  linkserver: [--device=MCXN947:FRDM-MCXN947, --core=cm33_core0]
  jlink: [--device=MCXN947_M33_0]
""")
    settings = build.runner_settings(tmp_path)
    assert settings["jlink"]["device"] == "MCXN947_M33_0"
    (tmp_path / "build").mkdir()
    image = tmp_path / "build/main.elf"
    image.write_bytes(b"fake")
    sha = probe_mcp.digest(image.read_bytes())
    record = {"images": {"main": sha}, "runners": {"main": settings}}
    monkeypatch.setattr(probe_mcp, "current_build", lambda *_: record)
    native = probe_mcp.Native()
    args = {"project": str(tmp_path), "role": "main", "serial": "USB123"}
    flash = {"serial": "USB123", "sha256": sha}
    with pytest.raises(ValueError, match="serial"):
        native.call("set_device", {**args, "serial": "bad"})
    native.call("set_device", args)
    with pytest.raises(ValueError, match="digest"):
        native.call("flash", {**flash, "sha256": "bad"})
    native.call("set_device", args)
    calls = []

    def fake_run(command, **kw):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, "ok", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert native.call("flash", flash) == (False, "ok")
    assert calls[1][:-1] == [
        "LinkServer",
        "flash",
        "--probe",
        "USB123",
        "MCXN947:FRDM-MCXN947",
        "load",
    ]
    with pytest.raises(ValueError, match="set_device"):
        native.call("flash", flash)
    settings["linkserver"]["device"] = "MCXA153:FRDM-MCXA153"
    with pytest.raises(ValueError, match="disagree"):
        native.call("set_device", args)


def test_auto_install(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    python = tmp_path / ".venv" / installer.BIN / installer.PY
    python.parent.mkdir(parents=True)
    python.touch()
    args = ["--agent", "codex", "--agent-only", "--auto-probe"]
    installer.main(args)
    assert not Path(".codex").exists()
    installer.main([*args, "--apply"])
    assert "fpoc.probe_mcp" in Path(".codex/config.toml").read_text()


def test_native_snapshot(tmp_path, monkeypatch):
    from unittest.mock import MagicMock

    (tmp_path / "build").mkdir()
    (tmp_path / "build/main.elf").write_bytes(b"test")
    target = {
        "project": str(tmp_path),
        "role": "main",
        "sha256": probe_mcp.digest(b"test"),
        "serial": "USB123",
        "device": "MCXN947:FRDM-MCXN947",
        "core": "cm33_core0",
    }
    sockets = [MagicMock(), MagicMock()]
    for port, sock in enumerate(sockets, start=3333):
        sock.__enter__.return_value.getsockname.return_value = ("127.0.0.1", port)
    monkeypatch.setattr(probe_mcp.socket, "socket", MagicMock(side_effect=sockets))
    server = MagicMock()
    server.__enter__.return_value = server
    server.poll.return_value = None
    launch = MagicMock(return_value=server)
    monkeypatch.setattr(subprocess, "Popen", launch)
    run = MagicMock(return_value=subprocess.CompletedProcess([], 0, "registers", ""))
    monkeypatch.setattr(subprocess, "run", run)
    assert probe_mcp.snapshot(target) == (False, "registers")
    command = launch.call_args.args[0]
    assert command[:4] == ["LinkServer", "gdbserver", "--probe", "USB123"]
    assert command[-4:] == ["-c", "cm33_core0", target["device"], "--attach"]
    assert "info registers" in run.call_args.args[0]
    server.terminate.assert_called_once()
