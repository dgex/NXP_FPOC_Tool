"""Two stdio services. Only explicit CLI commands can build, record or package."""

import re
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP

from . import board, catalog, nxp
from .build import doctor
from .evidence import render, status
from .project import Brief, create, inside, load_json, project

sdk = FastMCP("fpoc-sdk")
lab = FastMCP("fpoc-lab")


@sdk.tool()
def find_examples(target: str, query: str = "", limit: int = 4) -> dict[str, object]:
    """Rank installed example.yml entries matching board[@core] and all words. Check flags before build."""
    return catalog.examples(target, query, limit)


@sdk.tool()
def cite_source(
    source: Literal["sdk", "docs"], path: str, term: str, page: int = 1, limit: int = 4
) -> dict[str, object]:
    """Bounded literal excerpts from a relative SDK or approved docs path. PDFs cover four pages starting at page."""
    return catalog.lookup(source, path, term, page, limit)


@lab.tool()
def preflight() -> dict[str, object]:
    """Report local SDK and PATH tools. Does not install, connect to probes or flash."""
    return doctor()


@lab.tool()
def start_project(brief_file: str) -> dict[str, object]:
    """Create an isolated starter from examples/name.json or briefs/name.json. Never replace existing work."""
    if not re.fullmatch(r"(examples|briefs)/" + catalog.NAME + r"\.json", brief_file):
        raise ValueError("Expected examples/name.json or briefs/name.json")
    brief = Brief.model_validate(load_json(inside(Path.cwd(), brief_file)))
    result = create(brief)
    if brief.checks:
        result["report"] = render(*project(brief.name))
    return result


@lab.tool()
def project_status(name: str) -> dict[str, object]:
    """Check feasibility gaps, firmware identity and latest serial evidence. Return compact results."""
    return status(*project(name))


@sdk.tool()
def check_board(brief_file: str) -> dict[str, object]:
    """Check board, core, config, package and seed pins in briefs/NAME.json, examples/NAME.json or output/NAME/brief.json."""
    if not re.fullmatch(
        r"(?:(?:examples|briefs)/"
        + catalog.NAME
        + r"\.json|output/"
        + catalog.NAME
        + r"/brief\.json)",
        brief_file,
    ):
        raise ValueError("Expected a project brief within the workbench")
    return board.check_board(Brief.model_validate(load_json(inside(Path.cwd(), brief_file))))


@sdk.tool()
def trace_board(board_name: str, revision: str, term: str) -> dict[str, object]:
    """Look up a reference, net or node in a locally indexed board revision. PDF hits are leads only."""
    return nxp.lookup(board_name, revision, term)


@sdk.tool()
def device_pin(board_name: str, pad: str) -> dict[str, object]:
    """Return one package ball and supported peripherals from the local NXP database."""
    return nxp.device_pin(board_name, pad)
