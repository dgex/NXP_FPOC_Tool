"""Check the selected NXP components against real SDK inputs."""

import json
import os
from pathlib import Path

import pytest

from fpoc import build, catalog, environment, nxp
from fpoc._vendor import check_identity
from fpoc.board import check_board
from fpoc.project import Brief, load_json

BASE = Path(__file__).resolve().parents[1]


def brief(name="mcx"):
    return Brief.model_validate(load_json(BASE / "examples" / (name + "-checked.json")))


@pytest.fixture
def installed(tmp_path, monkeypatch):
    with monkeypatch.context() as m:
        import os

        m.setenv("PATH", os.environ["PATH"])
        if "FPOC_SDK" not in os.environ and environment.SETTINGS.exists():
            m.setenv("FPOC_SDK", json.loads(environment.SETTINGS.read_text())["FPOC_SDK"])
        if not os.getenv("FPOC_SDK"):
            pytest.skip("MCUXpresso SDK not configured")
        m.chdir(tmp_path)
        yield tmp_path


def test_no_external_archive(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FPOC_NXP_ZIP", "nonexistent.zip")
    nxp.CACHE.mkdir()
    nxp.SETTINGS.write_text('{"archive":"obsolete.zip"}')
    assert "archive" not in nxp.settings()
    assert nxp.setup()["devices"] == 375


def test_no_generated_output_on_error(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "fpoc.board.check_board",
        lambda b: {
            "blocked": False,
            "targets": [{"role": "main", "board_name": "FRDM-MCXN947", "package_id": "MCXN947VDF"}],
        },
    )
    monkeypatch.setattr(nxp, "invoke", lambda *_: {"ok": False, "stage": "no tool"})
    with pytest.raises(ValueError, match="no tool"):
        nxp.generate(tmp_path, brief(), "main")
    assert not (tmp_path / "generated/main").exists()


def test_mixed_config_exports(tmp_path):
    files = [tmp_path / "pin_mux.c", tmp_path / "clock_config.c"]
    original = "processor: MCXN947\npackage_id: MCXN947VDF\nboard: FRDM-MCXN947\n"
    for file in files:
        file.write_text(original)
    assert not check_identity(files, "FRDM-MCXN947", {"MCXN947VDF"})
    for field in ("MCXN947VDF", "FRDM-MCXN947", "processor: MCXN947"):
        files[1].write_text(original.replace(field, "other"))
        assert check_identity(files, "FRDM-MCXN947", {"MCXN947VDF"})


def test_document_index_expiry(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sample = Path("test.csv")
    sample.write_text("text")
    monkeypatch.setattr(
        nxp,
        "invoke",
        lambda *_: {
            "nets": {"FOO": ["U1.A1", "J1.2"]},
            "parts": {},
            "warnings": [],
            "pages": 0,
            "leads": {},
        },
    )
    nxp.index_docs("FRDM-MCXN947", "C", None, sample, None)
    assert nxp.lookup("FRDM-MCXN947", "C", "J1.2")["nets"][0]["net"] == "FOO"
    with pytest.raises(ValueError, match="No board"):
        nxp.lookup("FRDM-MCXN947", "D", "J1.2")
    sample.write_text("different")
    with pytest.raises(ValueError, match="changed"):
        nxp.lookup("FRDM-MCXN947", "C", "J1.2")


def test_wide_schematic_excerpt(tmp_path, monkeypatch):
    from types import SimpleNamespace

    (tmp_path / "board.pdf").touch()
    monkeypatch.setenv("FPOC_DOCS", str(tmp_path))
    monkeypatch.setattr(catalog.shutil, "which", lambda name: "/usr/bin/pdftotext")
    output = SimpleNamespace(stdout=b"\f" + b" " * 1200 + b"R55      R56")
    monkeypatch.setattr(catalog.subprocess, "run", lambda *a, **kw: output)
    hit = catalog.lookup("docs", "board.pdf", "r55", page=6)["matches"][0]
    assert hit["page"] == 7 and hit["excerpt"] == "R55  R56"


def text_pdf(path, pages):
    """Write a minimal PDF with one line of Helvetica text per page."""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        None,
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    kids = []
    for text in pages:
        stream = b"BT /F1 12 Tf 72 700 Td (" + text.encode() + b") Tj ET"
        objects.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents %d 0 R"
            b" /Resources << /Font << /F1 3 0 R >> >> >>" % (len(objects))
        )
        kids.append(b"%d 0 R" % len(objects))
    objects[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(kids), len(kids))
    body, offsets = b"%PDF-1.4\n", []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(body))
        body += b"%d 0 obj\n%s\nendobj\n" % (number, obj)
    xref = len(body)
    body += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    body += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    body += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref,
    )
    path.write_bytes(body)


def test_pdf_lookup_without_pdftotext(tmp_path, monkeypatch):
    text_pdf(
        tmp_path / "board.pdf", ["intro", "J1 pin 2 is R55", "R56 here", "nothing", "R55 again"]
    )
    monkeypatch.setenv("FPOC_DOCS", str(tmp_path))
    monkeypatch.setattr(catalog.shutil, "which", lambda name: None)
    hits = catalog.lookup("docs", "board.pdf", "r55", page=2)["matches"]
    assert [h["page"] for h in hits] == [2, 5]
    assert "J1 pin 2 is R55" in hits[0]["excerpt"]
    assert catalog.lookup("docs", "board.pdf", "r55", page=9)["matches"] == []
    (tmp_path / "bad.pdf").write_bytes(b"not a pdf")
    with pytest.raises(ValueError, match="Could not read bad.pdf"):
        catalog.lookup("docs", "bad.pdf", "r55")


def test_doctor_ignores_java_jlink(tmp_path, monkeypatch):
    def program(folder, name):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("")
        (folder / name).chmod(0o755)

    jdk = tmp_path / "jdk" / "bin"
    program(jdk, "JLink")
    monkeypatch.setattr(build, "segger_bases", lambda: [str(tmp_path / "programs")])
    monkeypatch.setenv("PATH", str(jdk))
    assert build.segger_jlink() is None
    for version in ("JLink_V798", "JLink_V1012"):
        segger = tmp_path / "programs" / "SEGGER" / version
        program(segger, "JLinkExe")
        program(segger, "JLinkGDBServerCLExe")
    assert build.segger_jlink() == str(
        tmp_path / "programs" / "SEGGER" / "JLink_V1012" / "JLinkExe"
    )
    onpath = tmp_path / "onpath"
    program(onpath, "JLinkExe")
    program(onpath, "JLinkGDBServerCLExe")
    monkeypatch.setenv("PATH", os.pathsep.join([str(jdk), str(onpath)]))
    assert build.segger_jlink() == str(onpath / "JLinkExe")


def test_static_console_clock(tmp_path):
    h, a, i = [tmp_path / n for n in ("board.h", "app.h", "init.c")]
    h.write_text(
        "#define BOARD_DEBUG_UART_CLK_ATTACH kFRO12M_to_FLEXCOMM4\n#define BOARD_DEBUG_UART_INSTANCE 4U\n#define BOARD_DEBUG_UART_CLK_FREQ 12000000U\n"
    )
    a.write_text(
        "#define DEMO_LPUART LPUART4\n#define DEMO_LPUART_CLK_FREQ CLOCK_GetLPFlexCommClkFreq(4u)\n"
    )
    init = (
        "CLOCK_AttachClk(BOARD_DEBUG_UART_CLK_ATTACH); CLOCK_SetClkDiv(kCLOCK_DivFlexcom4Clk, 1u);"
    )
    i.write_text(init)
    plan = brief().targets[0].nxp
    assert nxp.check_console(h, a, i, plan)["divider"] == 1
    i.write_text(init.replace("1u", "2u"))
    with pytest.raises(ValueError):
        nxp.check_console(h, a, i, plan)


def test_device_table_and_real_clock_checker(installed):
    assert nxp.device_pin("FRDM-MCXN947", "P4_2")["functions"]["LP_FLEXCOMM2"] == "LPFLEXCOMM_P2"
    for name, ball, clock in (("mcx", "A1", 150000000), ("rt1170", "L13", 996000000)):
        b = brief(name)
        result = check_board(b)
        assert not result["blocked"], result
        checked = result["targets"][0]["nxp"]
        assert ball in checked["balls"].values()
        assert int(checked["outputs"][0]["found_hz"]) == clock
        b.targets[0].nxp.clocks[0].hz = clock // 2
        bad = check_board(b)
        assert bad["blocked"] and "CLOCK_FREQ_MISMATCH" in str(bad)
    b = brief()
    b.targets[0].nxp.routes["P1_8"].signal = "LPFLEXCOMM_P1"
    assert check_board(b)["blocked"]
    b = brief()
    b.targets[0].nxp.part = "MCXN947VAB"
    assert check_board(b)["blocked"]


def test_vendor_net_and_bom(installed):
    # Synthetic connectivity only. No wiring recommendation for the actual board.
    net = installed / "nets.csv"
    net.write_text("net,refdes,pin\nEXAMPLE,U1,A1\nEXAMPLE,J99,3\nEXAMPLE,R1,1\n")
    bom = installed / "bom.csv"
    b = brief()
    t = b.targets[0]
    t.revision = "test"
    t.nxp.mcu_ref = "U1"
    route = t.nxp.routes["P1_8"]
    route.endpoint = "J99.3"
    for pop in ("yes", "no"):
        bom.write_text("refdes,value,populated\nU1,MCU,yes\nJ99,header," + pop + "\n")
        nxp.index_docs(t.board_name, t.revision, None, net, bom)
        report = check_board(b)
        assert report["blocked"] == (pop == "no"), report
        assert "shared with" in str(report)
    route.endpoint = "J99.1"
    assert "unique direct net" in str(check_board(b))
    route.endpoint = "J99.3"
    net.write_text(net.read_text() + "OTHER,J99,3\n")
    nxp.index_docs(t.board_name, t.revision, None, net, None)
    assert "unique direct net" in str(check_board(b))


def test_vendor_generator_with_fixture_export(installed, monkeypatch):
    """Exercise real generator wiring without requiring an installed GUI application."""
    import os

    if os.name != "posix":
        pytest.skip("POSIX test executable")
    exe = installed / "MCUX_CFG_26.12/bin/tools"
    exe.parent.mkdir(parents=True)
    exe.write_text("""#!/bin/sh
set -eu
# Decline new MEX creation so the NXP generator exercises its bundled template.
[ "$2" = "-Load" ] || exit 1
[ "$4" = "-HeadlessTool" ] && [ "$6" = "-ExportSrc" ] || exit 2
out="$7/cm33_core0/board"
mkdir -p "$out"
base="$FPOC_SDK"
if [ -d "$base/mcuxsdk" ]; then base="$base/mcuxsdk"; fi
board="$base/examples/_boards/frdmmcxn947"
if [ "$5" = Pins ]; then
    cp "$board"/driver_examples/lpuart/polling/pin_mux.* "$out/"
else
    cp "$board"/clock_config.[ch] "$out/"
fi
""")
    exe.chmod(0o700)
    monkeypatch.setenv("MCUX_CONFIG_TOOLS_PATH", str(exe.parent.parent))
    result = nxp.generate(installed, brief(), "main")
    assert result["ok"] and not result["linked"]
    assert (installed / "generated/main/pin_mux.c").is_file()
    with pytest.raises(ValueError, match="existing candidate"):
        nxp.generate(installed, brief(), "main")


def test_all_board_defaults():
    from fpoc.vendor import DATA, Components

    tables = Components()
    missing = nxp.setup()["missing_default_devices"]
    assert missing == dict.fromkeys(["FRDM-MCXW72", "MCX-W72-EVK", "MCXW72-LOC"], "MCXW727CMFTA")
    for board in missing:
        with pytest.raises(ValueError, match="MCXW727CMFTA"):
            nxp.device_pin(board, "P1_0")
        with pytest.raises(ValueError, match="Pin validation unavailable"):
            nxp.invoke("check", {"board": board})
    for name in tables.files:
        if name.startswith(DATA + "devices/"):
            rows = json.loads(tables.read(name))
            assert isinstance(rows, list) and rows, name
