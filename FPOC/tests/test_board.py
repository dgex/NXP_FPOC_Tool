import json
import shutil
from pathlib import Path

import pytest

from fpoc.board import check_board, pin_settings
from fpoc.build import build, checked_headers, compiled_ports, current_build
from fpoc.evidence import evaluate, status
from fpoc.project import Brief, create, digest, fingerprint, load_json, project, save
from fpoc.sdk import attach, project_sdk

BASE = Path(__file__).resolve().parents[1]


@pytest.fixture
def port(tmp_path, monkeypatch, sdk):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FPOC_SDK", str(sdk))
    brief = Brief.model_validate(load_json(BASE / "examples/mcx-uart.json"))
    target = brief.targets[0]
    base = sdk / "examples/_boards/frdmmcxn947"
    seed = sdk / "examples" / target.seed
    seed.mkdir(parents=True)
    pins = base / target.seed / "pin_mux.c"
    pins.parent.mkdir(parents=True)
    (base / "cm33_core0").mkdir()
    (sdk / "COPYING-BSD-3").write_text("test")
    (base / "board.h").write_text(
        '#define BOARD_NAME "FRDM-MCXN947"\n#define BOARD_DEBUG_UART_BASEADDR (uint32_t) LPUART4\n'
    )
    (base / "cm33_core0/example.yml").write_text(
        "board.toolchains: [+armgcc@debug, +armgcc@release]\n"
    )
    (seed / "example.yml").write_text(
        "app:\n  boards:\n    frdmmcxn947@cm33_core0: [-armgcc@release, +armgcc@ram_debug]\n"
    )
    (seed / "demo.c").write_text("/* SPDX-License-Identifier: BSD-3-Clause */\nint main() {}")
    (seed / "CMakeLists.txt").write_text(
        "mcux_add_source(BASE_PATH ${SdkRootDirPath} SOURCES examples/" + target.seed + "/demo.c)"
    )
    pins.write_text("""/*
package_id: MCXN947VDF
PORT_SetPinMux(PORT1,8U,kPORT_MuxAlt0);
*/
const port_pin_config_t cfg = { .mux=kPORT_MuxAlt2, };
PORT_SetPinConfig(PORT1,8U,&cfg);
PORT_SetPinMux(PORT1,9U,kPORT_MuxAlt2);
""")
    return sdk, brief, target, pins


@pytest.mark.parametrize(
    ("attr", "value"),
    [
        ("board", "frdmmcxn947"),
        ("board", "frdmmcxn947@cm33_core1"),
        ("board_name", "FRDM-MCXN947T"),
        ("package_id", "MCXN947VKL"),
        ("config", "release"),
        ("config", "invalid"),
        ("seed_pins", {"P1_8": "ALT0"}),
        ("seed_pins", {"P1_16": "ALT2"}),
        ("seed_pins", {"P1_8": "ALT2", "PORT1_8": "ALT2"}),
        ("resources", {"console": ["P1_8"], "gpio": ["PIO1_8"]}),
        ("resources", {"console": ["LPUART4"], "sensor": ["LP_FLEXCOMM4"]}),
    ],
)
def test_conflicts_stop_work_before_compiler(port, attr, value):
    sdk, b, t, _pins = port
    setattr(t, attr, value)
    assert check_board(b)["blocked"]
    with pytest.raises(ValueError):
        create(b, sdk)
    with pytest.raises(ValueError):
        build(Path("output/mcx-uart"), b)


def test_seed_warnings(port):
    _, b, t, _ = port
    t.config = "ram_debug"
    t.resources = {"sensor": ["PORT1_16", "P1_17", "LPSPI4"]}
    result = check_board(b)
    assert not result["blocked"]
    notes = result["targets"][0]["review"]
    assert any("U6" in note for note in notes)
    assert any("console" in note for note in notes)


def test_rt_signal_and_ambiguous_mcx(port):
    _, b, _t, pins = port
    calls = "IOMUXC_SetPinMux(\n IOMUXC_GPIO_AD_B0_12_LPUART1_TX, 0U);"
    assert list(pin_settings(calls)) == [("GPIO_AD_B0_12", "LPUART1_TX", 1)]
    pins.write_text(pins.read_text() + "PORT_SetPinMux(PORT1,8U,kPORT_MuxAlt3);")
    assert check_board(b)["blocked"]


def test_compile_database_and_drift(port, tmp_path):
    sdk, b, t, pins = port
    create(b, sdk)
    root, brief = project(b.name)
    assert project_sdk(root) == sdk
    assert not (root / "DEMO.md").exists()
    assert not (root / "REPORT.md").exists()
    with pytest.raises(ValueError):
        evaluate(brief, b"")
    db = tmp_path / "compile_commands.json"
    for invalid in ("other.c", "examples/_boards/other/pin_mux.c"):
        db.write_text(json.dumps([{"directory": str(sdk), "file": invalid}]))
        with pytest.raises(ValueError):
            compiled_ports(tmp_path, sdk, t)
    db.write_text(json.dumps([{"directory": str(sdk), "file": str(pins)}]))
    ports = compiled_ports(tmp_path, sdk, t)
    (root / "build").mkdir()
    (root / "build/main.elf").write_bytes(b"fixture")
    save(
        root / "build/build.json",
        {
            "inputs": fingerprint(root),
            "sdk": brief.sdk,
            "images": {"main": digest(b"fixture")},
            "ports": {"main": ports},
            "headers": {"main": checked_headers(sdk, t, ports)},
        },
    )
    assert status(root, brief)["build"] == "current"
    header = sdk / "examples/_boards/frdmmcxn947/board.h"
    previous = header.read_bytes()
    header.write_text("changed")
    with pytest.raises(ValueError, match="board.h"):
        current_build(root, brief)
    header.write_bytes(previous)
    pins.write_text("changed")
    with pytest.raises(ValueError, match="SDK board source changed"):
        current_build(root, brief)


def test_attach_invalidates_prior_build_inputs(port):
    sdk, b, _, _ = port
    create(b, sdk)
    root, brief = project(b.name)
    previous = fingerprint(root)
    attach(root, brief, sdk, replace=True)
    assert previous != fingerprint(root)


def test_invalid_sdk_does_not_publish_partial_project(port):
    sdk, b, _, _ = port
    (sdk / "MCUX_VERSION").write_text("CURRENT_YEAR=25\nVERSION_MAJOR=09\nVERSION_MINOR=00\n")
    with pytest.raises(ValueError, match="requires SDK"):
        create(b, sdk)
    assert not Path("output/mcx-uart").exists()


def test_legacy_snapshot_and_build_identity(port):
    sdk, brief, _, _ = port
    create(brief, sdk)
    root, brief = project(brief.name)
    (root / "sdk.json").unlink()
    shutil.copytree(sdk.parent, root / "sdk")
    (root / "sdk/snapshot-id").write_bytes(b"original")
    from fpoc.project import sources

    files = sources(root)
    files["sdk/snapshot-id"] = digest(b"original")
    files["brief.json"] = digest((root / "brief.json").read_bytes())
    (root / "build").mkdir()
    (root / "build/main.elf").write_bytes(b"legacy")
    record = {
        "inputs": digest(json.dumps(files, sort_keys=True).encode()),
        "sdk": brief.sdk,
        "images": {"main": digest(b"legacy")},
    }
    save(root / "build/build.json", record)
    assert current_build(root, brief) == record
    assert project_sdk(root) == (root / "sdk/mcuxsdk").resolve()
    with pytest.raises(ValueError, match="already exists"):
        attach(root, brief, sdk, replace=True)
    assert current_build(root, brief) == record
