"""Quality gates, deviations, guidelines and the page index from unmodified NXP scripts."""

import json
import shutil
from pathlib import Path

import pytest
from click.testing import CliRunner

from fpoc import library, quality, workspace
from fpoc.cli import cli
from fpoc.project import Brief, load_json
from fpoc.staged import parse
from fpoc.vendor import Components

BASE = Path(__file__).resolve().parents[1]
SEEDED = "int main(void)\n{\n    return 0;\n}\n"
RECORD = """# Deviations

## D-001
- rule: 2.2 no unused variables
- file: main.c
- line: 7
- flag: -Wunused-variable
- rationale: kept for bring-up
- risk: none
- milestone: main
"""


@pytest.fixture
def app(tmp_path, monkeypatch):
    """A legacy project whose main.c was seeded from SEEDED, with a current build record."""
    monkeypatch.chdir(tmp_path)
    brief = Brief.model_validate(load_json(BASE / "examples/mcx-checked.json"))
    root = tmp_path / "output" / brief.name
    (root / "build").mkdir(parents=True)
    (root / "firmware/main").mkdir(parents=True)
    shutil.copyfile(BASE / "examples/mcx-checked.json", root / "brief.json")
    (root / "build/build.json").write_text(json.dumps({"inputs": "current"}))
    monkeypatch.setattr(quality, "fingerprint", lambda _root: "current")
    monkeypatch.setattr(quality, "project_sdk", lambda _root: tmp_path)
    monkeypatch.setattr(quality, "origins", lambda _t, _sdk: {"main.c": SEEDED.encode()})
    return root, brief


def built(root, sources, warnings=()):
    """Write firmware sources, a build log and the kept compile_commands.json."""
    folder = (root / "firmware/main").resolve()
    for name, text in sources.items():
        (folder / name).write_text(text)
    log = ["[1/2] Building C object CMakeFiles/app.dir/main.c.obj"]
    log += [f"{folder / name}:{line}:9: warning: {text}" for name, line, text in warnings]
    (root / "build/main.log").write_text("\n".join(log) + "\n")
    commands = [
        {
            "directory": str(root / "build"),
            "file": str(folder / "main.c"),
            "command": "arm-none-eabi-gcc -Wall -O0 -c main.c",
        }
    ]
    (root / "build/main.compile_commands.json").write_text(json.dumps(commands))


def test_vendor_includes_quality_scripts():
    files = Components().files
    for name in (
        quality.STUBS,
        quality.WARNINGS,
        quality.REGISTRATION,
        quality.DEVIATIONS,
        quality.GUIDELINES,
        quality.DEFAULT_GUIDELINE,
        library.INDEX,
        *quality.LIBRARIES,
    ):
        assert name in files
    assert "board-migrator/scripts/journal.py" not in files


def test_parse_keeps_lists_and_codes():
    text = (
        "RESULT=fail\nERROR[WG_WARNING]: a.c:1: x\nWAIVED[D-001]: a.c:2: y\nDEV[D-002]=ok\n  NOTE"
    )
    assert parse(text) == {
        "result": "fail",
        "errors": [{"code": "WG_WARNING", "message": "a.c:1: x"}],
        "waived": [{"code": "D-001", "message": "a.c:2: y"}],
        "devs": {"D-002": "ok"},
    }


def test_seeded_code_passes_and_new_findings_block(app):
    root, brief = app
    built(root, {"main.c": SEEDED})
    assert quality.gate(root, brief)["passed"]
    assert (root / "checks/main/stub_scan.md").is_file()

    text = (
        SEEDED
        + "/* TODO: wire the sensor */\nint probe(void)\n{\n    int unused;\n    return 0;\n}\n"
    )
    built(
        root,
        {"main.c": text, "orphan.c": "void orphan(void) { (void)0; }\n"},
        [("main.c", 8, "unused variable 'unused' [-Wunused-variable]")],
    )
    result = quality.gate(root, brief)["roles"][0]
    assert not result["passed"]
    assert {e["code"] for e in result["stubs"]["errors"]} >= {"STUB_MARKER"}
    assert result["warnings"]["errors"][0]["code"] == "WG_WARNING"
    assert result["registration"]["errors"][0]["code"] == "REG_NOT_BUILT"


def test_inherited_stub_does_not_block(app, monkeypatch):
    root, brief = app
    seeded = SEEDED + "/* TODO: board specific */\n"
    monkeypatch.setattr(quality, "origins", lambda _t, _sdk: {"main.c": seeded.encode()})
    built(root, {"main.c": seeded})
    stubs = quality.gate(root, brief, only="stubs")["roles"][0]["stubs"]
    assert stubs["passed"]
    assert stubs["stub_blocking"] == "0"
    assert any("TODO" in i["message"] for i in stubs["inherited"])


def test_missing_seed_counts_as_authored(app, monkeypatch):
    root, brief = app

    def missing(_root):
        raise ValueError("Missing project SDK")

    monkeypatch.setattr(quality, "project_sdk", missing)
    built(root, {"main.c": SEEDED + "/* TODO */\n"})
    result = quality.gate(root, brief, only="stubs")["roles"][0]
    assert "Seed origin unavailable" in result["note"]
    assert not result["passed"]


def test_stale_build_is_refused(app, monkeypatch):
    root, brief = app
    built(root, {"main.c": SEEDED})
    monkeypatch.setattr(quality, "fingerprint", lambda _root: "changed")
    with pytest.raises(ValueError, match="stale"):
        quality.gate(root, brief)
    assert quality.gate(root, brief, only="stubs")["passed"]


def test_approved_deviation_waives_warning(app):
    root, brief = app
    text = SEEDED + "int probe(void)\n{\n    int unused;\n    return 1;\n}\n"
    built(root, {"main.c": text}, [("main.c", 7, "unused variable 'unused' [-Wunused-variable]")])
    folder = root / "deviations/main"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "deviations.md").write_text(RECORD)

    listing = quality.deviations(root, brief)
    assert not listing["passed"]
    assert listing["roles"][0]["devs"]["D-001"].startswith("pending")
    assert not quality.gate(root, brief, only="warnings")["passed"]

    with pytest.raises(ValueError, match="verbatim"):
        quality.approve(root, brief, "D-001", "  ")
    with pytest.raises(ValueError, match="No deviation D-002"):
        quality.approve(root, brief, "D-002", "Approved")
    assert quality.approve(root, brief, "D-001", "Approved")["status"] == "approved"
    warnings = quality.gate(root, brief, only="warnings")["roles"][0]["warnings"]
    assert warnings["passed"]
    assert warnings["waived"][0]["code"] == "D-001"

    (folder / "deviations.md").write_text(RECORD.replace("risk: none", "risk: low"))
    assert quality.deviations(root, brief)["roles"][0]["devs"]["D-001"].startswith("unbound")
    assert not quality.gate(root, brief, only="warnings")["passed"]


def test_guidelines_join_default_and_project_files(app, tmp_path):
    root, _ = app
    (root / "guidelines").mkdir()
    (root / "guidelines/team.md").write_text("# Team\n\nPrefix symbols with app_.\n")
    extra = tmp_path / "extra.txt"
    extra.write_text("Extra rule X-42.\n")
    result = quality.guidelines(root, [extra])
    assert result["passed"]
    assert result["guidelines_files_count"] == "2"
    text = (root / "checks/effective_guidelines.md").read_text()
    assert text.index("Embedded C guidelines") < text.index("Prefix symbols") < text.index("X-42")
    (root / "guidelines/empty.md").write_text("")
    assert not quality.guidelines(root)["passed"]


def test_cli_quality_and_deviations(app):
    root, _ = app
    built(root, {"main.c": SEEDED + "/* FIXME */\n"})
    runner = CliRunner()
    done = runner.invoke(cli, ["quality", "mcx-checked", "--only", "stubs"])
    assert done.exit_code == 1
    assert "Quality gates failed" in done.output
    (root / "deviations/main").mkdir(parents=True, exist_ok=True)
    (root / "deviations/main/deviations.md").write_text(RECORD)
    done = runner.invoke(
        cli, ["deviations", "approve", "D-001", "mcx-checked", "--answer", "Approved as written"]
    )
    assert done.exit_code == 0, done.output
    assert runner.invoke(cli, ["deviations", "list", "mcx-checked"]).exit_code == 0


def test_page_index(tmp_path, monkeypatch):
    monkeypatch.delenv("FPOC_DOCS", raising=False)
    project = Path(workspace.scaffold("docs", tmp_path)["project"])
    monkeypatch.chdir(project)
    Path("hardware.yaml").write_text("documentation:\n  mode: local-only\n")
    Path("documents/notes.md").write_text("# Console\n\nLPUART4 runs at 115200 baud.\n")
    built = library.index_documents(30)
    assert built["complete"]
    assert built["roles"]["documents"]["index_docs"] == "1"
    hits = library.query("LPUART4 baud")["hits"]
    assert hits[0]["file"] == "notes.md"
    assert hits[0]["page"] == 1
    assert "115200" in library.page("notes.md", 1)["pages"][0]["text"]
    assert library.cite("notes.md", 1)["valid"]
    assert not library.cite("notes.md", 9)["valid"]
    cites = tmp_path / "cites.json"
    cites.write_text(json.dumps({"a": {"doc": "notes.md", "page": 1}}))
    assert library.check_citations([cites])["passed"]
    cites.write_text(json.dumps({"a": {"doc": "notes.md", "pages": [1, 3]}}))
    assert not library.check_citations([cites])["passed"]
    assert Path(".fpoc/inputs_index/index.json").is_file()
