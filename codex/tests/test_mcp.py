import asyncio
import os
import shutil
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from fpoc.catalog import index

BASE = Path(__file__).resolve().parents[1]


def test_stdio_servers(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FPOC_SDK", str(tmp_path))
    shutil.copytree(BASE / "examples", "examples")
    Path("examples/example.yml").write_text("hello:\n  boards:\n    myboard: []\n")
    Path("MCUX_VERSION").write_text("CURRENT_YEAR=26\nVERSION_MAJOR=09\nVERSION_MINOR=00\n")
    index()

    async def exercise(service):
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "fpoc.cli", "serve", service],
            env={**os.environ, "PYTHONPATH": str(BASE)},
        )
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {t.name for t in tools.tools}
            if service == "sdk":
                assert names == {
                    "find_examples",
                    "cite_source",
                    "check_board",
                    "trace_board",
                    "device_pin",
                }
                result = await session.call_tool("find_examples", {"target": "myboard"})
                assert result.structuredContent["total"] == 1
                result = await session.call_tool(
                    "cite_source",
                    {"source": "sdk", "path": "examples/example.yml", "term": "hello"},
                )
                assert result.structuredContent["matches"][0]["line"] == 1
                result = await session.call_tool(
                    "check_board", {"brief_file": "examples/rt-boot.json"}
                )
                assert result.structuredContent["blocked"]
                assert (
                    await session.call_tool("check_board", {"brief_file": "../brief.json"})
                ).isError
            else:
                assert names == {"preflight", "start_project", "project_status"}
                assert not (await session.call_tool("preflight", {})).isError
                result = await session.call_tool(
                    "start_project", {"brief_file": "examples/rt-boot.json"}
                )
                assert not result.isError
                result = await session.call_tool("project_status", {"name": "rt-boot"})
                assert result.structuredContent["bench"] == "pending"
                assert (
                    await session.call_tool(
                        "start_project", {"brief_file": "examples/rt-boot.json"}
                    )
                ).isError

    for service in ("sdk", "lab"):
        asyncio.run(exercise(service))
