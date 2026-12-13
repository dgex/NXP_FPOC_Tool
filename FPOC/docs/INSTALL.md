# Install FPOC Workbench 0.10.2 and build your first application

## Start with three messages

Download the ZIP. Give its local path to your coding agent or extract it and open **FPOC-Workbench/**. Use an approved agent that can read files and run local commands. Send each message separately. You do not need to type terminal commands.

**1. Install the skills**

> Install the FPOC skills from this package for this workspace. Follow START-HERE.md and verify the five skills. Stop before installing dependencies.

**2. Prepare the computer**

> Run fpoc-installer. Check my dependencies, reuse what is installed and install the missing build tools and SDK after I approve the plan. Verify setup.

**3. Start the FPOC**

> $nxp-fpoc Create a new project called RT1170-Display.

In the 0.11.0 source tree, the skill creates the workspace and returns a folder link. Ask it to review your documents and start firmware when ready. [Single-project guide](WORKSPACES.md)

You may need to reload your client, approve a download, accept licenses or complete a sign-in. Python 3.11+ is needed for dependency setup. A missing uv can be installed privately in the workspace. Windows supports automated tool packages through MCUXpresso Installer. Linux and macOS system packages may need manual installation.

See [START-HERE.md](../START-HERE.md) for the instructions your agent follows. The rest of this guide is the manual alternative.

Follow the manual steps 1–7 on a development computer. The first example builds an MCXN947 UART echo project. No board, probe, ChipDocs login or Config Tools installation is needed to compile that example. For the RT1170 display use the alternative in step 7.

## 1. Download and extract the package

1. Review [the NXP notice](../NXP-NOTICE.md) and its license links before proceeding.
2. Open [the 0.10.2 release](https://github.com/dgex/NXP_FPOC_Tool/releases/tag/fpoc-v0.10.2) and select **FPOC-Workbench-0.10.2.zip** under Assets. The automatic GitHub source archives contain the repository checkout.
3. Extract once into a short, writable location such as `C:/NXP/FPOC-Workbench` or `~/FPOC-Workbench`. Keep hidden directories. The selected NXP components are ready in `vendor/`. No Board Migrator download or installation is required.
4. Open the folder containing **install.py**, **pyproject.toml** and **AGENTS.md** in your approved client. Open a terminal in that location. For a Git checkout, use the `FPOC/` subfolder.

## 2. Check prerequisites

```sh
python --version
uv --version
```

Use Python 3.11 or newer. For the manual uv commands below install uv through your approved software portal. In agent mode, approved setup can install a private copy using Python venv and pip.

- Use [Python 3.11 or newer](https://www.python.org/downloads/) and [uv](https://docs.astral.sh/uv/getting-started/installation/). The preview uses Python's standard library. On Linux or macOS substitute `python3` if needed.
- Read the [NXP notice](../NXP-NOTICE.md), [agreement](../vendor/LICENSE.txt) and [AI addendum](../vendor/LICENSE_ADDENDUM.txt). The workbench checks the included components against vendor/files.json. Leave vendor/ intact.
- On Windows, use the [MCUXpresso Installer](https://www.nxp.com/design/design-center/software/development-software/mcuxpresso-software-and-tools-/mcuxpresso-installer:MCUXPRESSO-INSTALLER) for tool packages. The extension steps use VS Code's `code` command. Node.js installation uses winget. A company software portal may supply these prerequisites.
- Keep the workspace writable. Use a short path on Windows. The installer does not accept licenses, sign in, modify global PATH or program hardware. Use your own approval for system dialogs.

## 3. Choose your agent

For Vero Coder the five skills are in `.verorules/skills/`. GitHub Copilot and Codex use `.agents/skills/`. Other clients can open AGENTS.md. See the [client guide](CLIENTS.md) for global Vero installation and custom instruction exports. Use the following prompt for guided setup, or continue in the terminal.

> Read AGENTS.md and use fpoc-installer. Check my computer for MCX and i.MX RT development, show me the missing tools, then apply the setup I approve. Leave the board untouched.

## 4. Preview the setup

For automatic selection the agent runs `python -B install.py --auto --agent vero` (or the appropriate client name). If no SDK is found it proposes downloading the SDK. On Windows it selects missing build tools. Optional debugging and configuration tools remain separate. After approval it repeats the command with `--apply`. If uv is missing, the installer uses a private copy in .local/fpoc-bootstrap. Firmware commands then work with `python run.py doctor` and `python run.py build NAME`. To review a manual setup instead, run the following.

```sh
python -B install.py
```

Choose a client with `--agent copilot`, `--agent vero`, `--agent codex`, `--agent claude` or `--agent gemini`. The default is generic. Without `--apply` the command only reports the plan. It reads the verified NXP skill, guide and probe, runs the original `probe`, `tools`, `jlink-settings` and `jlink-path` checks and identifies the FPOC SDK and tools. A missing platform extension does not block a CLI firmware build. The agent checks MCP availability separately.

For Vero Coder, [the five project skills and optional global installation](CLIENTS.md#vero-coder) are independent of the SDK setup.

Look for the detected SDK and compiler. A missing SDK is expected on a new machine. The Python packages will be installed by the workspace sync. Missing VS Code extensions affect the corresponding integrations.

## 5. Install or reuse the build tools

Choose **one** of the paths below. Preview first and add `--apply` only after reviewing the proposed changes. First-time downloads need network access or prepared caches. The SDK subset occupied about 2 GiB in the Linux test. Allow additional space for downloads and builds.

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
- NXP Config Tools may still need [processor and board data](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.10.2/FPOC/docs/NXP.md#working-offline) for the exact version. The setup does not download private documents or contact a probe.

## 6. Verify the installation

```sh
uv run --locked fpoc doctor
uv run --locked fpoc nxp
uv run --locked fpoc pin FRDM-MCXN947 P1_8
uv run --locked fpoc check examples/mcx-checked.json --sdk "PATH"
uv run --locked fpoc check examples/rt1170-checked.json --sdk "PATH"
```

The component check should report 463 verified files, 375 populated device tables, 39 profiles and 33 templates. P1_8 should map to ball A1. The three MCXW72 profiles lack a matching default device table in the upstream data. They do not affect these two examples. Both example checks should end with `"blocked": false`. Confirm the physical revision and wiring before connecting any hardware.

A preview exits with 0 after producing its inventory. For an applied plan, 0 means the local tool checks completed, 2 indicates a reload or incomplete build setup, and 1 signals a failed step. Check MCP availability and perform the [first firmware build](../README.md#build-your-first-firmware) separately. Configured endpoints and successful compilation cannot establish live hardware behavior.

For the source workflow run `python -B install.py --guide skill`. Use `--guide rules` or a single section such as `--guide 2.2` to keep the agent context focused. The original NXP files and notices are included in vendor/.


## 7. Build and locate the firmware

For **FRDM-MCXN947 core 0** run the following.

```sh
uv run --locked fpoc init examples/mcx-checked.json --sdk "PATH"
uv run --locked fpoc build mcx-checked
uv run --locked fpoc status mcx-checked
```

Look for `"build": "current"`. Open `output/mcx-checked/firmware/main/main.c` to edit the application. The compiled image is `output/mcx-checked/build/main.elf`.

For **MIMXRT1170-EVKB M7 with RK055MHD091**, use the following instead.

```sh
uv run --locked fpoc init examples/rt1170-checked.json --sdk "PATH"
uv run --locked fpoc build rt1170-checked
uv run --locked fpoc status rt1170-checked
```

The image is `output/rt1170-checked/build/display.elf`. See [display bring-up](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.10.2/FPOC/docs/RT1170.md) before any authorized hardware operation.

Run init only once per project. On subsequent runs use status, edit the existing project and build again. If a build fails, inspect the first error in `output/NAME/build/ROLE.log`. For missing dependencies, rerun the preview. For a checksum error, restore the vendor directory from the same release. See [troubleshooting](../README.md#troubleshooting) for more help.
