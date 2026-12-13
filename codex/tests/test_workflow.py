import shutil
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest

from fpoc import catalog, evidence
from fpoc.project import Brief, create, digest, fingerprint, load_json, project, save

BASE = Path(__file__).resolve().parents[1]
ROW = b'{"check":"boot_evk","value":1,"unit":"flag"}\n'


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    shutil.copytree(BASE / "examples", "examples")
    return tmp_path


def add_board(sdk, brief):
    board = sdk / "examples/_boards" / brief.targets[0].board.split("@")[0]
    board.mkdir(parents=True)
    (board / "board.h").touch()


@pytest.fixture
def app(workspace, sdk):
    brief = Brief.model_validate(load_json(Path("examples/rt-boot.json")))
    brief.targets[0].revision = "test"
    brief.targets[0].review = "fixture"
    seed = sdk / "examples/demo_apps/hello_world"
    seed.mkdir(parents=True)
    (seed / "example.yml").write_text("hello:\n  boards:\n    evkbmimxrt1060: []\n")
    (seed / "CMakeLists.txt").touch()
    add_board(sdk, brief)
    create(brief, sdk)
    root, brief = project(brief.name)
    (root / "DEMO.md").write_text("Test fixture")
    (root / "build").mkdir()
    (root / "build/evk.elf").write_bytes(b"stub")
    save(
        root / "build/build.json",
        {
            "sdk": brief.sdk,
            "inputs": fingerprint(root),
            "compiler": "fixture",
            "images": {"evk": digest(b"stub")},
        },
    )
    return root, brief


def simulate(app, data=ROW):
    # Mock a finite serial window. No port is opened.
    with (
        patch("fpoc.evidence.serial.Serial") as port,
        patch("fpoc.evidence.time.monotonic", side_effect=[0, 0, 2]),
    ):
        port.return_value.__enter__.return_value.read.return_value = data
        return evidence.capture(*app, "test-port", 115200, 1, "test-user")


@pytest.mark.parametrize(
    "data",
    [
        ROW.replace(b'"flag"', b'"ms"'),
        ROW.replace(b":1", b":true"),
        ROW.replace(b":1", b":NaN"),
        ROW.replace(b":1", b':1,"value":1'),
        ROW.replace(b"boot_evk", b"other"),
        b"{",
        b"\xff",
    ],
)
def test_bad_samples(app, data):
    with pytest.raises(ValueError):
        evidence.evaluate(app[1], data)


def test_limits_and_counts(app):
    brief = app[1]
    brief.checks[0].samples = 2
    for data, ok in [
        (b"", False),
        (ROW, False),
        (ROW * 2, True),
        (ROW * 2 + ROW.replace(b":1", b":2"), False),
    ]:
        assert evidence.evaluate(brief, data)["boot_evk"]["passed"] is ok


def test_replay_and_no_overwrite(app, sdk):
    root, b = app
    assert evidence.evaluate(b, ROW)["boot_evk"]["passed"]
    with pytest.raises(ValueError):
        evidence.package(*app)
    with pytest.raises(ValueError):
        create(b, sdk)
    assert (root / "DEMO.md").read_text() == "Test fixture"


@pytest.mark.parametrize(
    "path", ["firmware/evk/main.c", "build/evk.elf", "brief.json", "evidence/*jsonl"]
)
def test_stale(app, path):
    simulate(app)
    assert evidence.status(*app)["ready_for_review"]
    file = next(app[0].glob(path))
    file.write_bytes(file.read_bytes() + b" ")
    assert not evidence.status(*app)["ready_for_review"]
    with pytest.raises(ValueError):
        evidence.package(*app)


def test_failed_new_run(app):
    simulate(app)
    simulate(app, ROW.replace(b":1", b":0"))
    assert evidence.status(*app)["bench"] == "fail"
    with pytest.raises(ValueError):
        simulate(app, b"broken")
    assert evidence.status(*app)["bench"] == "pending"


def test_package_manifest_and_exclusions(app):
    root, b = app
    (root / "NOTES.md").write_text("private")
    simulate(app)
    bundle = evidence.package(root, b)
    assert bundle == evidence.package(root, b)
    with zipfile.ZipFile(bundle["path"]) as archive:
        lines = archive.read("MANIFEST.sha256").decode().splitlines()
        assert len(lines) == len(archive.namelist()) - 1
        for line in lines:
            sha, name = line.split("  ", 1)
            assert digest(archive.read(name)) == sha
            assert not name.startswith(("NOTES", "evidence"))
            assert b"test-user" not in archive.read(name)


def test_resources_and_invalid_brief(workspace):
    raw = load_json(Path("examples/uart-pair.json"))
    raw["targets"][0]["resources"]["other"] = ["p4-2"]
    b = Brief.model_validate(raw)
    assert any("claimed" in s for s in b.gaps())
    raw["checks"].append(raw["checks"][0])
    with pytest.raises(ValueError):
        Brief.model_validate(raw)


def test_restrictions(workspace, monkeypatch):
    monkeypatch.setenv("FPOC_DOCS", str(workspace / "examples"))
    for path in ["../private.md", "/etc/hosts", "C:/tmp/file.md", "foo\\bar", "./file.md"]:
        with pytest.raises(ValueError):
            catalog.lookup("docs", path, "x")
    with pytest.raises(ValueError):
        project("../examples/rt-boot.json")
    (workspace / "outside.md").write_text("hello")
    try:
        (workspace / "examples/link.md").symlink_to(workspace / "outside.md")
    except OSError:
        pytest.skip("symlinks disabled")
    with pytest.raises(ValueError):
        catalog.lookup("docs", "link.md", "hello")


def test_index(workspace, monkeypatch):
    monkeypatch.setenv("FPOC_SDK", str(workspace))
    yml = workspace / "examples/example.yml"
    yml.write_text("lpuart_dma:\n  boards:\n    board@cm7: [+armgcc@debug]\n")
    with pytest.raises(ValueError):
        catalog.examples("board")
    assert catalog.index()["indexed"] == 1
    assert catalog.examples("board@cm4")["total"] == 0
    assert catalog.examples("board", "uart dma")["matches"][0]["target"] == "board@cm7"
    assert catalog.lookup("sdk", "examples/example.yml", "cm7")["matches"][0]["line"] == 3
    yml.write_text("lpuart_dma:\n  boards:\n    other: []\n")
    catalog.index()
    assert catalog.examples("board")["total"] == 0


def test_report_keeps_crc_precision(app):
    app[1].checks[0].minimum = 3421780262.0
    app[1].checks[0].maximum = 3421780262.0
    assert "3421780262" in evidence.report(*app)


def test_driver_import(workspace, sdk):
    b = Brief.model_validate(load_json(Path("examples/mcx-edma.json")))
    folder = Path("examples") / b.targets[0].seed
    folder.mkdir(parents=True)
    (folder / "example.yml").write_text("e:\n  boards:\n    frdmmcxn947@cm33_core0: []\n")
    (folder / "CMakeLists.txt").write_text(
        "mcux_add_source(BASE_PATH ${SdkRootDirPath} SOURCES " + folder.as_posix() + "/demo.c)"
    )
    (folder / "demo.c").write_text("/* SPDX-License-Identifier: BSD-3-Clause */\nint main() {}")
    (sdk / "COPYING-BSD-3").write_text("fixture")
    add_board(sdk, b)
    shutil.copytree(folder, sdk / folder)
    create(b, sdk)
    app = Path("output/mcx-edma/firmware/dut")
    assert (app / "main.c").read_bytes() == (folder / "demo.c").read_bytes()
    assert "SOURCES main.c" in (app / "CMakeLists.txt").read_text()
    b.name = "bad"
    (sdk / folder / "extra.c").touch()
    with pytest.raises(ValueError):
        create(b, sdk)
    assert not Path("output/bad").exists()


@pytest.mark.parametrize("wrong", [None, 4])
def test_echo8(wrong):
    from unittest.mock import Mock

    device = Mock()
    banner = b"LPUART EDMA example\r\nSend back received data\r\nEcho every 8 characters\r\n"
    device.read.side_effect = [banner[:12], banner[12:]] + [
        f"FPOC{i:04d}".encode() if i != wrong else b"bad" for i in range(10)
    ]
    device.write.return_value = 8
    trace = []
    with patch("fpoc.evidence.time.monotonic", return_value=0):
        data = evidence.echo8(device, 10, trace)
    assert len(trace) == 10
    assert device.write.call_count == 10
    assert b'"value": 0' in data if wrong is None else b'"value": 1' in data


def test_missing_banner():
    from unittest.mock import Mock

    device = Mock()
    device.read.return_value = b"wrong device"
    with patch("fpoc.evidence.time.monotonic", side_effect=[0, 2]), pytest.raises(ValueError):
        evidence.echo8(device, 1, [])
    device.write.assert_not_called()


def test_virtual_serial_capture(app):
    """Exercise pyserial through a temporary pseudoterminal with a test-only build."""
    import os

    if not hasattr(os, "openpty"):
        pytest.skip("no POSIX pseudoterminal")
    master, slave = os.openpty()
    try:
        evidence.capture(
            *app, os.ttyname(slave), 115200, 1, "fixture", ready=lambda: os.write(master, ROW)
        )
        assert evidence.status(*app)["bench"] == "pass"
    finally:
        os.close(slave)
        os.close(master)


def test_rk055mhd091_profile(workspace, sdk):
    b = Brief.model_validate(load_json(Path("examples/rt1170-display.json")))
    folder = Path("examples") / b.targets[0].seed
    folder.mkdir(parents=True)
    (folder / "example.yml").write_text("e:\n  boards:\n    evkbmimxrt1170@cm7: []\n")
    (folder / "CMakeLists.txt").write_text(
        "mcux_add_source(BASE_PATH ${SdkRootDirPath} SOURCES " + folder.as_posix() + "/demo.c)"
    )
    (folder / "demo.c").write_text("/* SPDX-License-Identifier: BSD-3-Clause */\nint main() {}")
    (sdk / "COPYING-BSD-3").write_text("fixture")
    add_board(sdk, b)
    shutil.copytree(folder, sdk / folder)
    create(b, sdk)
    for name in ["main.c", "pattern.h"]:
        assert (Path("output/rt1170-display/firmware/display") / name).read_bytes() == (
            BASE / "fpoc/panel" / name
        ).read_bytes()
    b.targets[0].board = "evkbmimxrt1170@cm4"
    b.name = "invalid-core"
    with pytest.raises(ValueError):
        create(b, sdk)


def test_reset_framing_stays_scoped(workspace, app):
    b = Brief.model_validate(load_json(Path("examples/rt1170-display.json")))
    boot = b'\0{"check":"panel_init","value":1,"unit":"flag"}\r\n'
    frame = b'{"check":"vblank","value":120,"unit":"events"}\r\n'
    assert evidence.evaluate(b, frame + boot + frame)["vblank"]["count"] == 1
    assert not evidence.evaluate(b, frame + boot)["vblank"]["passed"]
    for data in [b"\0" + boot, boot + boot, boot + frame * 2, boot + b"\0" + frame]:
        with pytest.raises(ValueError):
            evidence.evaluate(b, data)
    with pytest.raises(ValueError):
        evidence.evaluate(app[1], b"\0" + ROW)


def test_source_only_keeps_identity_without_debug_files(app):
    simulate(app)
    bundle = evidence.package(*app, source_only=True)
    with zipfile.ZipFile(bundle["path"]) as z:
        assert "build/build.json" in z.namelist()
        assert "firmware/evk/main.c" in z.namelist()
        assert not any(n.endswith(".elf") for n in z.namelist())


def test_only_expected_flash_layout():
    from fpoc.rt1170 import check_image

    data = bytearray(16384)
    data[:4] = b"FCFB"
    data[0x50:0x54] = (64 * 1024 * 1024).to_bytes(4, "little")
    data[0xC00:0xC04] = bytes.fromhex("d1002041")
    data[0xC14:0xC18] = (0x30001000).to_bytes(4, "little")
    check_image(data)
    for offset in (0, 0x50, 0xC00, 0xC14):
        bad = bytearray(data)
        bad[offset] ^= 1
        with pytest.raises(ValueError):
            check_image(bad)


@pytest.mark.parametrize("legacy_record", [False, True])
def test_shared_sdk_evidence_checks(app, sdk, legacy_record):
    root, _ = app
    if legacy_record:
        path = root / "build/build.json"
        record = load_json(path)
        record["sdk_sha256"] = "0" * 64
        save(path, record)
    simulate(app)
    (sdk / "examples/unrelated.txt").write_text("unrelated SDK edit")
    assert evidence.status(*app)["ready_for_review"]
    (sdk.parent / "manifests/west.yml").write_text("new manifest")
    state = evidence.status(*app)
    assert not state["ready_for_review"]
    assert "west manifest changed" in str(state["issues"])
