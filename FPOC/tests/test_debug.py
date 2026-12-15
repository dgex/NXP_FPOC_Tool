"""Runtime-debug helpers backed by the unmodified NXP Board Migrator scripts."""

import json
import shutil
import struct
from pathlib import Path

import pytest
from click.testing import CliRunner

from fpoc import debug
from fpoc.cli import cli
from fpoc.project import Brief, load_json
from fpoc.vendor import Components

BASE = Path(__file__).resolve().parents[1]
SVD = '<?xml version="1.0"?>\n<device>\n</device>\n'


def elf(symbols):
    """A minimal 32-bit little-endian ELF with only a symbol table."""
    strtab = b"\x00" + b"".join(name.encode() + b"\x00" for name in symbols)
    entries = [struct.pack("<IIIBBH", 0, 0, 0, 0, 0, 0)]
    offset = 1
    for name, value in symbols.items():
        entries.append(struct.pack("<IIIBBH", offset, value, 4, 0x11, 0, 1))
        offset += len(name) + 1
    symtab = b"".join(entries)
    str_at = 52
    sym_at = str_at + len(strtab) + (-len(strtab) % 4)
    sh_at = sym_at + len(symtab)
    header = bytearray(52)
    header[:7] = b"\x7fELF\x01\x01\x01"
    struct.pack_into("<I", header, 0x20, sh_at)
    struct.pack_into("<HH", header, 0x2E, 40, 3)
    sections = [
        struct.pack("<10I", *([0] * 10)),
        struct.pack("<10I", 0, 2, 0, 0, sym_at, len(symtab), 2, 1, 4, 16),
        struct.pack("<10I", 0, 3, 0, 0, str_at, len(strtab), 0, 0, 1, 0),
    ]
    pad = b"\x00" * (sym_at - str_at - len(strtab))
    return bytes(header) + strtab + pad + symtab + b"".join(sections)


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    brief = Brief.model_validate(load_json(BASE / "examples/mcx-checked.json"))
    root = tmp_path / "output" / brief.name
    (root / "build").mkdir(parents=True)
    shutil.copyfile(BASE / "examples/mcx-checked.json", root / "brief.json")
    (root / "build/main.elf").write_bytes(elf({"main": 0x1000, "SystemCoreClock": 0x20000000}))
    return root, brief


def test_vendor_includes_debug_scripts():
    files = Components().files
    for name in (debug.FAULT, debug.BUDGET, debug.SVD, debug.CLOCK):
        assert name in files
    assert Components().verify_all() == len(files)


def test_fault_decode():
    result = debug.fault({"cfsr": "0x00008200", "bfar": "0x0", "hfsr": "0x40000000"}, None)
    text = "\n".join(result["decode"])
    assert "FORCED" in text and "PRECISERR" in text and "NULL-pointer" in text
    assert "common-issues" in result["references"]
    assert Path(result["references"]["fault-registers"]).is_file()
    with pytest.raises(ValueError):
        debug.fault({}, None)
    with pytest.raises(ValueError):
        debug.fault({"cfsr": "nonsense"}, None)


def test_fault_elf_requires_stacked_frame(app):
    with pytest.raises(ValueError):
        debug.fault({"cfsr": "0x1"}, None, app[0] / "build/main.elf")


def test_budget_stops_without_progress(app):
    root, _ = app
    assert not debug.budget(root, "start", "main")["stop"]
    assert debug.budget(root, "flash", "main")["clock"] == "running"
    first = debug.budget(root, "iteration", "main", pc="0x12a4", serial_tail="boot\nhang")
    assert not first["stop"] and first["iterations_used"] == "1"
    second = debug.budget(root, "iteration", "main", pc="0x000012A4", serial_tail="hang")
    assert second["stop"] and second["reason"] == "no_progress"
    assert debug.budget(root, "check", "main")["stop"]
    summary = Path(debug.budget(root, "summary", "main")["summary"])
    assert summary.parent == (root / "debug").resolve() and "STOPPED" in summary.read_text()
    assert not debug.budget(root, "start", "main", force_new=True)["stop"]
    assert debug.budget(root, "status", "main")["iterations_used"] == "0"


def test_budget_needs_start(app):
    with pytest.raises(ValueError):
        debug.budget(app[0], "check", "other")


def test_clock_runtime(app):
    root, brief = app
    found = debug.clock_addr(root, brief)
    assert found["symbol_addr"] == "0x20000000"
    assert found["elf"]["matches_build_record"] is False
    ok = debug.clock_compare(root, brief, hex_bytes="80 D1 F0 08")
    assert ok["passed"] and ok["runtime_core_hz"] == "150000000"
    bad = debug.clock_compare(root, brief, hz=12000000)
    assert not bad["passed"] and bad["errors"][0]["code"] == "CLOCK_RUNTIME_MISMATCH"
    with pytest.raises(ValueError):
        debug.clock_compare(root, brief, hz=1, word="0x1")
    with pytest.raises(ValueError):
        debug.clock_addr(root, brief, "missing")


def test_clock_without_core_target_skips(app):
    root, brief = app
    brief.targets[0].nxp.clocks[0].core = False
    result = debug.clock_compare(root, brief, hz=150000000)
    assert result["result"] == "skip" and not result["passed"] and "core: true" in result["next"]


def test_svd_lookup(app, tmp_path, monkeypatch):
    root, brief = app
    folder = tmp_path / "ws/mcuxsdk/svd/MCXN947"
    folder.mkdir(parents=True)
    for core in ("cm33_core0", "cm33_core1"):
        (folder / f"MCXN947_{core}.xml").write_text(SVD)
    monkeypatch.setattr(debug, "project_sdk", lambda _: tmp_path / "ws/mcuxsdk")
    found = debug.svd(root, brief)
    assert found["svd_status"] == "found"
    assert found["svd_path"].endswith("MCXN947_cm33_core0.xml")
    (root / "svd").mkdir()
    (root / "svd/custom.xml").write_text(SVD)
    assert debug.svd(root, brief)["svd_source"] == "project"


def test_svd_without_sdk(app):
    result = debug.svd(*app)
    assert result["svd_status"] == "not_found" and "attach-sdk" in result["hint"]


def test_cli_budget_and_clock(app):
    runner = CliRunner()
    assert runner.invoke(cli, ["budget", "start", "mcx-checked"]).exit_code == 0
    for _ in range(2):
        done = runner.invoke(
            cli, ["budget", "iteration", "mcx-checked", "--pc", "none", "--serial-tail", "x"]
        )
    assert done.exit_code == 1 and json.loads(done.output[: done.output.rindex("}") + 1])["stop"]
    result = runner.invoke(cli, ["clock", "compare", "mcx-checked", "--word", "0x08F0D180"])
    assert result.exit_code == 0 and json.loads(result.output)["passed"]
    result = runner.invoke(cli, ["fault", "--xpsr", "0x3", "--lr", "0xFFFFFFFD"])
    assert result.exit_code == 0 and "HardFault" in result.output
