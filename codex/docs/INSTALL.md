# Set up FPOC with NXP Board Migrator

Open the extracted **FPOC-Workbench/** folder. The [fpoc-installer skill](../.agents/skills/fpoc-installer/SKILL.md) uses the bundled copy of NXP's `board-migrator-installer` 1.0.0 and adds the FPOC workspace steps. Start with this request in your [approved coding agent](CLIENTS.md).

> Read AGENTS.md and use the fpoc-installer skill. Check this computer for MCX and i.MX RT development. Reuse installed tools. Show me one list of the missing items. After approval, configure the workbench, set up the SDK if needed and check which Board Migrator MCP integrations work.

## Before starting

- Use [Python 3.11 or newer](https://www.python.org/downloads/) and [uv](https://docs.astral.sh/uv/getting-started/installation/). The preview uses Python's standard library. On Linux or macOS substitute `python3` if needed.
- Read the [NXP notice](../NXP-NOTICE.md), [agreement](../vendor/LICENSE.txt) and [AI addendum](../vendor/LICENSE_ADDENDUM.txt). The workbench verifies the included archive and reads it directly. Leave vendor/ intact.
- On Windows, use the [MCUXpresso Installer](https://www.nxp.com/design/design-center/software/development-software/mcuxpresso-software-and-tools-/mcuxpresso-installer:MCUXPRESSO-INSTALLER) for tool packages. The extension steps use VS Code's `code` command. Node.js installation uses winget. A company software portal may supply these prerequisites.
- Keep the workspace writable. Use a short path on Windows. The installer does not accept licenses, sign in, modify global PATH or program hardware. Use your own approval for system dialogs.

## Preview first

```sh
python -B install.py
```

Choose a client with `--agent copilot`, `--agent vero`, `--agent codex`, `--agent claude` or `--agent gemini`. The default is generic. Without `--apply` the command only reports the plan. It reads the verified NXP skill, guide and probe, runs the original `probe`, `tools`, `jlink-settings` and `jlink-path` checks and identifies the FPOC SDK and tools. A missing platform extension does not block a CLI firmware build. The agent checks MCP availability separately.

For Vero Coder, [the five project skills and optional global installation](CLIENTS.md#vero-coder) are independent of the SDK setup.

## Choose the setup that fits your machine

**Existing SDK, all platforms.** Supply your trusted west workspace. The first line previews the second. Add `--west-bin`, `--armgcc` or `--tools` for nonstandard locations. Use the Config Tools root containing bin/tools or bin/tools.exe.

```sh
python -B install.py --sdk "/path/to/sdk"
python -B install.py --sdk "/path/to/sdk" --apply
```

The program reuses saved FPOC paths, an existing west on PATH and an available Arm GNU compiler. If a west environment is missing, it creates a separate one and installs the selected SDK's scripts/requirements-base.txt. Only use an SDK you trust. If a different environment variable overrides your selection, resolve it before retrying.

**New Windows machine.** First compare the plan with the tools your company already supplies. To request all missing Windows packages, a fresh SDK and the project J-Link connection, run the following from PowerShell.

```powershell
python -B install.py --windows-tools all --fetch-sdk --configure-jlink
python -B install.py --windows-tools all --fetch-sdk --configure-jlink --apply
```

You can narrow the Windows selection, for example `--windows-tools build config`. Omit `--configure-jlink` if the host already exposes J-Link. For an existing workspace substitute `--sdk C:/NXP/sdk` for `--fetch-sdk`. A launch may pause for a reload. Restart the indicated client or terminal and rerun the command to recheck the machine. Review failed checks before retrying.

| Selection | Windows action for a missing component |
| --- | --- |
| mcux | Install the NXP MCUXpresso VS Code extension |
| build | Request MCUXpresso SDK Developer for Arm GNU, CMake, Git, Ninja and supporting tools |
| linkserver | Request LinkServer through MCUXpresso Installer |
| segger | Request SEGGER J-Link through MCUXpresso Installer |
| config | Request MCUXpresso Configuration Tools |
| node | Request Node.js LTS through winget |
| jlink | Install the Klievan J-Link MCP VS Code extension |

The NXP installer runs one package at a time. The wrapper checks the component exit codes in each installation dump. If another instance is open, close its window before retrying. If a Node.js installation window is still open, finish it and rerun the preview before requesting another install.

**New Linux or macOS workspace.** NXP's system-tool installation workflow supports Windows. Use approved packages for [Git](https://git-scm.com/downloads), [CMake](https://cmake.org/download/), [Ninja](https://github.com/ninja-build/ninja/releases) and [Arm GNU](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads). For optional debugging use [Node.js](https://nodejs.org/en/download) and [SEGGER](https://www.segger.com/downloads/jlink/). Then request FPOC workspace setup separately.

```sh
python3 -B install.py --fetch-sdk --armgcc /opt/arm-gnu
python3 -B install.py --fetch-sdk --armgcc /opt/arm-gnu --apply
```

## What changes

- The workspace syncs its Python dependencies from uv.lock into `.venv/`. This includes the Python imports checked by the NXP installer.
- The optional SDK download uses [the v26.09.00 manifest](https://github.com/nxp-mcuxpresso/mcuxsdk-manifests/tree/v26.09.00) and verifies the manifest commit before west updates core, CMSIS, components, MCX and RT devices, and SDK examples. These repositories can take several minutes and multiple gigabytes. Additional middleware may be required for other projects.
- New SDK files go under `.local/fpoc-sdk/`. The isolated SDK Python environment lives in `.local/fpoc-west/`. An existing SDK is never overwritten. The SDK index and local paths reside in `.fpoc/`.
- Project settings already point to ChipDocs. Sign in personally in the host when authorized. Codex users can run `codex mcp login chipdocs`. The installer cannot complete OAuth for you. The VS Code extension supplies `mcuxpresso-tools` only to compatible clients. Installing an extension does not guarantee that an independent Codex process sees its tools.
- With `--configure-jlink`, FPOC checks the installed extension version and Node.js path, finds standalone.js, and appends a missing J-Link entry to `.codex/config.toml` for `--agent codex` or `.mcp.json` for compatible JSON clients. A detected Windows SEGGER location is passed to the server. Existing entries are preserved, conflicting entries stop setup, and changed settings have a backup under `.fpoc/`. Keep machine-specific changes out of Git. Reopen the client to load changes. See [client setup](SETUP.md#board-migrator-mcp-integrations) for nonstandard extension paths.
- NXP Config Tools may still need [processor and board data](NXP.md#working-offline) for the exact version. The setup does not download private documents or contact a probe.

## Verify

```sh
uv run --locked fpoc doctor
uv run --locked pytest -q tests/test_cli.py
uv run --locked fpoc check examples/mcx-checked.json
uv run --locked fpoc check examples/rt1170-checked.json
```

A preview exits with 0 after producing its inventory. For an applied plan, 0 means the local tool checks completed, 2 indicates a reload or incomplete build setup, and 1 signals a failed step. Check MCP availability and perform the [first firmware build](../README.md#build-your-first-firmware) separately. Configured endpoints and successful compilation cannot establish live hardware behavior.

For the source workflow run `python -B install.py --guide skill`. Use `--guide rules` or a single section such as `--guide 2.2` to keep the agent context focused. The original NXP files and notices are included in vendor/.
