# Setup and agent connections

Use an approved, trusted checkout. Run `uv sync --locked` once. A new machine needs network or a prepared package cache. No cloud model is called by the workbench itself.

## SDK and tools

Use a working [MCUXpresso SDK west installation](https://github.com/nxp-mcuxpresso/mcuxsdk-manifests) with the required devices, CMSIS, components, drivers and examples. For these examples use release v26.09.00. Set up the SDK's Python dependencies, CMake, Ninja, Arm GNU compiler and west. First verify that the vendor hello_world builds for your board. The workbench environment is separate from the SDK's Python environment. A legacy IDE-only SDK ZIP lacks the required west layout.

Run once with your own directories. The west directory contains the west executable. The Arm GNU directory contains bin. The SDK path may be the west workspace or its mcuxsdk folder.

```powershell
uv run --locked fpoc configure --sdk C:/NXP/sdk --west-bin C:/NXP/sdk-venv/Scripts --armgcc C:/NXP/arm-gnu --docs C:/NXP/approved-docs
```

```sh
uv run --locked fpoc configure --sdk /opt/nxp/sdk --west-bin /opt/nxp/sdk-venv/bin --armgcc /opt/arm-gnu
uv run --locked fpoc doctor
uv run --locked fpoc find evkbmimxrt1060 hello_world --limit 1
```

Configure replaces ignored `.fpoc/paths.json` and refreshes the index. Omit optional paths when already on PATH or unneeded. Environment variables FPOC_SDK, FPOC_DOCS, FPOC_WEST_BIN and ARMGCC_DIR override saved values. Restart running MCP servers after path changes. Use `uv run --locked fpoc index` after SDK updates. Unrecognized or boardless example.yml files are counted as skipped. A metadata match is only a candidate. Check local_cmake and verify target dependencies, core, memory config and restrictions on the installed release.

## Two local stdio servers

| Name | Launch from checkout root | Available tools |
| --- | --- | --- |
| fpoc-sdk | `uv run --locked fpoc serve sdk` | find_examples, cite_source, check_board, device_pin, trace_board |
| fpoc-lab | `uv run --locked fpoc serve lab` | preflight, start_project, project_status |

For a client launched elsewhere, use the executable path for uv and prefix the argument list with `"--directory", "ABSOLUTE_WORKBENCH_PATH"`. These two stdio services run locally. The optional ChipDocs server connects to NXP over HTTPS. If project-level settings are unavailable, register the two stdio commands in the client. For VS Code, consult the [MCP configuration reference](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) for the active harness. For a client with a separate skills directory, copy the four skill folders together, preserving sibling links. Keep the workbench as the working directory. No global client settings are changed by this repository.

Ask the agent to call preflight and find_examples for `frdmmcxn947` with query `lpuart edma`. If tools are missing, check the workspace trust, cwd and uv executable. Run `uv run --locked pytest tests/test_mcp.py -q` to exercise the wire protocol independently.

See [NXP data and Config Tools](NXP.md) for local registration and ChipDocs sign-in. Optional integrations follow the [Board Migrator guide](https://community.nxp.com/t5/Agentic-AI-Development/Getting-Started-with-Board-Migrator-Port-Your-Firmware-to-an-NXP/ta-p/2434886/jump-to/first-unread-message). Use approved chipdocs access for missing device references. The MCUXpresso extension can help discover installed tools and probes. Use an approved J-Link MCP or MCUXpresso with LinkServer for programming and debugging. Those services are separate and are neither installed nor impersonated by this tool.

## Local references and confidentiality

```sh
uv run --locked fpoc cite sdk examples/_boards/frdmmcxn947/driver_examples/lpuart/edma_transfer/cm33_core0/app.h DEMO_LPUART
uv run --locked fpoc cite docs schematic.pdf R170 --page 7
```

PDF search requires pdftotext on PATH. It checks four physical pages per call. Scans, diagrams and logical sheet numbers need visual review. Point the docs root only at files approved for the active agent. Local processing does not prevent the agent client sending returned excerpts to its model. Use an approved environment and pseudonymous project names. Keep unrelated documents and credentials outside all configured roots.
