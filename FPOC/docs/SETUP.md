# Setup and agent connections

Use an approved, trusted checkout. Run `uv sync --locked` once. A new machine needs network or a prepared package cache. No cloud model is called by the workbench itself.

See [guided installation](INSTALL.md) for the NXP installer skill, automatic SDK download and optional workspace J-Link configuration.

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

Configure replaces ignored `.fpoc/paths.json` and refreshes the index. Omit optional paths when already on PATH or unneeded. Environment variables FPOC_SDK, FPOC_DOCS, FPOC_WEST_BIN and ARMGCC_DIR override saved values. Use `uv run --locked fpoc index` after SDK updates. Unrecognized or boardless example.yml files are counted as skipped. A metadata match is only a candidate. Check local_cmake and verify target dependencies, core, memory config and restrictions on the installed release.

## Board Migrator MCP integrations

The workbench uses the three integrations listed in the Board Migrator 1.0.0 package under `docs/installation_guide.md`, section 5. Its `docs/ARCHITECTURE.md` shows the same three names. The skills run local checks and builds through `uv run --locked fpoc`. No Python MCP server runs in this workspace.

For a CLI smoke test run `uv run --locked pytest -q tests/test_cli.py`. For the firmware workflow, run `uv run --locked fpoc doctor`, then use `find`, `cite`, `pin`, `trace`, `check`, `init`, `build` and `status` as described in the [tutorial](../README.md). Run commands from the workbench directory. For another working directory use `uv --directory /absolute/path/to/FPOC-Workbench run --locked fpoc doctor`.

### chipdocs

This is the only shared service address in the distribution. Use the project-level Codex TOML or the MCP JSON for compatible clients. See [agent profiles](CLIENTS.md). Follow [NXP data and ChipDocs sign-in](NXP.md#chipdocs) when remote lookup is authorized. If unavailable, use approved local documentation and record which facts remain unverified.

### mcuxpresso-tools

Enable MCUXpresso for VS Code from [NXP Semiconductors](https://marketplace.visualstudio.com/publishers/NXPSemiconductors) in a compatible host. Check the client tool list for `mcuxpresso-tools`. If exposed, use SDK repository, supported board and toolchain discovery before creating a project. It can also help inspect an ELF or linker script. Board Migrator supplies no universal standalone server URL or executable for this extension. A separate Codex session may lack access even when VS Code has the extension. In that case continue with the workbench CLI.

### jlink

For authorized probe work, Board Migrator references the [J-Link MCP extension](https://marketplace.visualstudio.com/items?itemName=Klievan.jlink-mcp) and its [source](https://github.com/klievan/jlink-mcp). Install the approved extension, Node.js and required probe backend separately. If the host already provides `jlink`, use that entry. For manual registration, verify the actual installed extension directory and use the following TOML in your personal Codex settings. Replace the example path first.

```toml
[mcp_servers.jlink]
command = "node"
args = ["/absolute/path/to/klievan.jlink-mcp-VERSION/out/mcp/standalone.js"]
required = false
```

The path may change after extension upgrades. The SEGGER backend may also need `JLINK_INSTALL_DIR` pointing to the installed software. Verify the intended board, probe serial and authorization before connecting, resetting or writing flash. The extension is optional for building.

### Upgrade from v0.3.0

Use a fresh extraction or update the checkout and run `uv sync --locked`. If you manually added `fpoc-sdk` or `fpoc-lab` to a separate client configuration, remove those two entries and restart the client. No global agent settings are modified by the workbench. Keep your existing SDK, personal credentials and project backups outside the release ZIP.

## Local references and confidentiality

```sh
uv run --locked fpoc cite sdk examples/_boards/frdmmcxn947/driver_examples/lpuart/edma_transfer/cm33_core0/app.h DEMO_LPUART
uv run --locked fpoc cite docs schematic.pdf R170 --page 7
```

PDF search requires pdftotext on PATH. It checks four physical pages per call. Scans, diagrams and logical sheet numbers need visual review. Point the docs root only at files approved for the active agent. Local processing does not prevent the agent client sending returned excerpts to its model. Use an approved environment and pseudonymous project names. Keep unrelated documents and credentials outside all configured roots.
