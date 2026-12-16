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

The workbench uses the three integrations listed in the Board Migrator 1.0.0 package under `docs/installation_guide.md`, section 5. As in Board Migrator, `chipdocs` and `mcuxpresso-tools` are recommended and `jlink` is required for flash and debug. Its `docs/ARCHITECTURE.md` shows the same three names. The skills run local checks and builds through `uv run --locked fpoc`. No Python MCP server runs in this workspace.

For the firmware workflow, run `uv run --locked fpoc doctor`, then use `find`, `cite`, `pin`, `trace`, `check`, `init`, `build` and `status` as described in the [tutorial](../README.md). Run commands from the workbench directory. For another working directory use `uv --directory /absolute/path/to/FPOC-Workbench run --locked fpoc doctor`.

### chipdocs

This is the only shared service address in the distribution. Use the project-level Codex TOML or the MCP JSON for compatible clients. See [agent profiles](CLIENTS.md). Follow [NXP data and ChipDocs sign-in](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.13.2/FPOC/docs/NXP.md#chipdocs) when remote lookup is authorized. If unavailable, use approved local documentation and record which facts remain unverified.

### mcuxpresso-tools

Enable MCUXpresso for VS Code from [NXP Semiconductors](https://marketplace.visualstudio.com/publishers/NXPSemiconductors) in a compatible host. Check the client tool list for `mcuxpresso-tools`. If exposed, use SDK repository, supported board and toolchain discovery before creating a project. It can also help inspect an ELF or linker script. Board Migrator supplies no universal standalone server URL or executable for this extension. A separate Codex session may lack access even when VS Code has the extension. In that case continue with the workbench CLI.

### jlink

As in Board Migrator, the `jlink` MCP server is required for any flash, reset or runtime debug, and the agent has no other path to the board. It is not needed to install, check or build. FPOC uses the [J-Link MCP extension](https://marketplace.visualstudio.com/items?itemName=Klievan.jlink-mcp) ([source](https://github.com/klievan/jlink-mcp)).

**Prerequisites for both clients**

1. Install [Node.js](https://nodejs.org/en/download) 18 or newer and the [SEGGER J-Link software](https://www.segger.com/downloads/jlink/). On Windows the MCUXpresso Installer can supply J-Link (`--windows-tools segger node`).
2. Install the extension from the Marketplace or with `code --install-extension Klievan.jlink-mcp` (`--windows-tools jlink` on Windows).

**Vero Coder 2.3.8 on Windows** reads `mcpServers` in `%APPDATA%\Code\User\globalStorage\ace-dma.vero-dev\settings\vero_mcp_settings.json`. A native VS Code entry or workspace `.mcp.json` alone does not register the server there. Open Vero once. Standard Windows dependency setup (`--auto --agent vero`) previews registration and enables it with `--apply` when prerequisites are available. Use `--no-configure-jlink` to skip it. Vero starts the server after reload. Missing prerequisites or conflicting settings produce a warning and leave build setup available. If its tool list lacks `jlink`, preview this repair from the folder containing `install.py`. It skips SDK setup and skill exports.

```powershell
python -B install.py --agent vero --agent-only --configure-jlink
```

Check the displayed path and entry. After approval repeat with `--apply`. Add `--configure-jlink` to full setup to make registration errors fatal. The installer locates Node and the installed extension's `out/mcp/standalone.js`. It sets `JLINK_INSTALL_DIR` to the newest SEGGER folder under Program Files containing both JLink.exe and a J-Link GDB server. The Java linker on PATH is ignored.

The repair saves a unique backup next to the existing settings and adds only `jlink` without automatic approvals. JSON formatting may change. If an existing entry differs, review it in Vero. After an extension update, rerun setup or the repair to refresh the versioned path. Only an otherwise matching entry in the same extensions directory is eligible. Disabled and customized entries are preserved.

**GitHub Copilot** uses the extension's native VS Code registration. Skip `--configure-jlink`. For versioned SEGGER folders set `jlinkMcp.jlink.installDir` in VS Code user settings to the installed folder. Back up `settings.json` before editing.

**Verify in the intended client.** Reload the VS Code window and open a new session. Ask it to list its `jlink` tools and run `check_setup`. Confirm that SEGGER software is found. A missing probe with the board disconnected or an unspecified device does not indicate a registration failure.

**Probe types.** The default backend drives SEGGER J-Link, J-Link OB and J-Link EDU probes. MCU-Link, CMSIS-DAP and ST-Link probes use the server's OpenOCD backend (`PROBE_TYPE=openocd`), which needs OpenOCD, is marked beta and has no RTT. For full support, use a SEGGER probe or MCU-Link with J-Link firmware.

**Agents outside VS Code (for example Codex).** Install the extension and Node.js as above, then run the installer with `--configure-jlink`. It finds the installed extension version, its `standalone.js` and Node.js, and adds a `jlink` entry to `.codex/config.toml` for `--agent codex` or `.mcp.json` for other JSON clients. A detected SEGGER folder is passed as `JLINK_INSTALL_DIR`. For a manual Codex entry, check the installed extension folder and replace the example path:

```toml
[mcp_servers.jlink]
command = "node"
args = ["/absolute/path/to/klievan.jlink-mcp-VERSION/out/mcp/standalone.js"]
required = false
```

The path changes after extension updates, so rerun `--configure-jlink` after an update. Keep `required = false` so that build-only sessions still start when the server is unavailable. Verify the intended board, probe serial and authorization before connecting, resetting or writing flash.

### Upgrade from v0.3.0

Use a fresh extraction or update the checkout and run `uv sync --locked`. If you manually added `fpoc-sdk` or `fpoc-lab` to a separate client configuration, remove those two entries and restart the client. Vero registration during approved Windows dependency setup changes the user settings described above. Keep your existing SDK, personal credentials and project backups outside the release ZIP.

## Local references and confidentiality

```sh
uv run --locked fpoc cite sdk examples/_boards/frdmmcxn947/driver_examples/lpuart/edma_transfer/cm33_core0/app.h DEMO_LPUART
uv run --locked fpoc cite docs schematic.pdf R170 --page 7
```

PDF search uses pdftotext when it is on PATH and otherwise pypdf, which is slower and can lay out wide schematic sheets differently. It checks four physical pages per call. Scans, diagrams and logical sheet numbers need visual review. Point the docs root only at files approved for the active agent. Local processing does not prevent the agent client sending returned excerpts to its model. Use an approved environment and pseudonymous project names. Keep unrelated documents and credentials outside all configured roots.
