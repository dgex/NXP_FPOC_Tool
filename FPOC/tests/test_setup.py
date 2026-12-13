import os
from pathlib import Path

import pytest
from click.testing import CliRunner

from fpoc.cli import cli
from fpoc.project import load_json


@pytest.fixture
def fresh(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ("FPOC_SDK", "FPOC_WEST_BIN", "ARMGCC_DIR", "FPOC_DOCS"):
        monkeypatch.delenv(name, raising=False)
    # setup populates these variables for this process
    monkeypatch.setattr(os, "environ", os.environ.copy())
    (tmp_path / "workspace with spaces/mcuxsdk/examples").mkdir(parents=True)
    (tmp_path / "workspace with spaces/mcuxsdk/MCUX_VERSION").write_text(
        "CURRENT_YEAR=26\nVERSION_MAJOR=09\nVERSION_MINOR=00\n"
    )
    (tmp_path / "workspace with spaces/mcuxsdk/examples/example.yml").write_text(
        "hello:\n  boards:\n    demo: []\n"
    )
    return tmp_path / "workspace with spaces"


def test_setup_paths(fresh):
    result = CliRunner().invoke(cli, ["setup"], input=f'"{fresh}"\n\n\n')
    assert result.exit_code == 0, result.output
    assert "Indexed 1" in result.output
    assert load_json(Path(".fpoc/paths.json"))["FPOC_SDK"] == str(fresh)
    assert Path(".fpoc/catalog.json").is_file()


def test_invalid_setup_preserves_settings(fresh):
    Path(".fpoc").mkdir()
    settings = Path(".fpoc/paths.json")
    settings.write_text('{"FPOC_SDK":"previous"}')
    for answers in (".\n", f"{fresh}\n.\n\n"):
        result = CliRunner().invoke(cli, ["setup"], input=answers)
        assert result.exit_code != 0
        assert load_json(settings)["FPOC_SDK"] == "previous"
