# FPOC Workbench for MCX and i.MX RT

[Download the complete ZIP](https://github.com/dgex/NXP_FPOC_Tool/releases/download/fpoc-v0.11.0/FPOC-Workbench-0.11.0.zip) · [Release and SHA-256](https://github.com/dgex/NXP_FPOC_Tool/releases/tag/fpoc-v0.11.0) · [Agent setup](docs/CLIENTS.md) · [Workflow](#fpoc-workflow) · [Architecture](#architecture) · [Pin and clock checks](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.11.0/FPOC/docs/ADVANCED.md#check-pins-clocks-and-wiring)

**One ZIP contains the firmware CLI, five skills and the NXP components used by FPOC.** The installer, pin and clock checks, device tables and board document parsers work directly from `vendor/`. The package has no nested ZIP or migration workflow.

**New users** can follow the [step-by-step installation guide](docs/INSTALL.md) from download to first ELF.

> **NXP license notice.** The included NXP software is provided under the [NXP Online Code Hosting Software License Agreement](vendor/LICENSE.txt) and [AI Addendum](vendor/LICENSE_ADDENDUM.txt). By receiving or using the software you enter into that agreement with NXP. Read [the notice](NXP-NOTICE.md) and both documents before proceeding. Use only for authorized systems.

Field application engineers can select an MCUXpresso SDK example, check the target's pins and clocks, adapt the firmware and reproduce a local build. The same workflow runs from a terminal or a coding assistant with file access. SDKs, build tools and Python dependencies are separate from the ZIP. First setup may need network access.

## Install the ZIP and create a project

1. Extract the named Workbench ZIP and open the folder containing `AGENTS.md` and `install.py` in your coding agent. [Release assets](https://github.com/dgex/NXP_FPOC_Tool/releases)
2. Ask the agent to set up the five workspace skills using stage 1 of the first-time guide. [Skill setup](START-HERE.md#2-set-up-the-workspace-skills)
3. Ask `fpoc-installer` to check the SDK and build tools. Review the plan and approve the setup you want. [Dependency setup](START-HERE.md#3-set-up-the-sdk-and-build-tools)
4. Send the project creation prompt.

   > $nxp-fpoc Create a new project called RT1170-Display.

5. Open the folder the agent returns. Add your schematics and device documents there, then ask `nxp-fpoc` to review them and start firmware. [First project walkthrough](START-HERE.md#4-create-a-project)

The agent runs the toolkit commands. Each project has its own workspace and can reuse the toolkit, SDK and build tools. [Agent compatibility](docs/CLIENTS.md) · [Manual setup and troubleshooting](docs/INSTALL.md)

## Folder layout for multiple projects

This example keeps the extracted toolkit beside `Projects/` and groups reusable resources under `Shared/`. `FPOC-Template/` is the name used here for the extracted `FPOC-Workbench/` folder. The project skill creates named workspaces under `Projects/` by default. Set up `Shared/` yourself if you want this layout, then give the installer the SDK and tool paths. Point `FPOC_DOCS` at `Shared/Library/` to share selected references across projects.

```text
NXP-FPOC/
├── Shared/
│   ├── SDKs/
│   │   ├── 26.09.00/
│   │   └── 26.03.00/
│   ├── Tools/
│   └── Library/
│       ├── Devices/
│       ├── Boards/
│       ├── Displays/
│       └── Extensions/
├── Projects/
│   ├── RT1170-Display/
│   ├── MCXN947-Motor-Control/
│   └── RT595-Audio/
└── FPOC-Template/
```

### Inside a project workspace

Open `RT1170-Display/` as its own workspace in the coding agent. The skill creates `hardware/`, `documents/`, `build/`, `logs/`, and the project instructions during workspace creation. It adds `brief.json`, `sdk.json` and `firmware/<role>/` when it initializes firmware. In this example, `main` is the firmware role. `source/`, `board/` and `drivers/` show one way to organize that role as the application grows.

```text
RT1170-Display/
├── firmware/
│   └── main/
│       ├── source/
│       ├── board/
│       ├── drivers/
│       └── CMakeLists.txt
├── hardware/
│   ├── board/
│   ├── display/
│   ├── extensions/
│   └── wiring/
├── documents/
│   ├── reference-manual/
│   ├── datasheets/
│   ├── errata/
│   └── application-notes/
├── build/
├── logs/
├── PROJECT.md
├── hardware.yaml
├── AGENTS.md
├── brief.json
├── sdk.json
├── run.py
├── .fpoc/
├── .agents/
└── .gitignore
```

Keep project schematics and wiring in `hardware/` and device references in `documents/`. Record the exact revisions and connector mapping in `hardware.yaml`, and keep decisions and open questions in `PROJECT.md`. A successful build writes the ELF to `build/` and compiler output to `logs/`. [Project workspace guide](docs/WORKSPACES.md)

## FPOC workflow

```mermaid
flowchart TD
    Download["Download the FPOC Workbench ZIP"] --> Agent["Open it with an AI coding agent"]
    Agent --> Skills["Install and verify the five skills"]
    Skills --> Installer["fpoc-installer: check and install approved dependencies"]
    Installer --> Start["nxp-fpoc: confirm the target and SDK choice"]
    Builder["NXP SDK Builder or an existing west workspace"] --> Start
    Start --> Fit["fpoc-fit: check board, core, package, pins and clocks"]
    References["Board schematics and device databases"] --> Fit
    ConfigTools["NXP Config Tools"] -. optional configuration candidates .-> Fit
    Fit --> Init["FPOC CLI: validate and record the SDK in output/NAME/sdk.json"]
    Init --> Firmware["fpoc-firmware: adapt and build with the project SDK"]
    Firmware --> Build["ELF and build logs"]
    Firmware -->|Build or bring-up issue| Debug["fpoc-debug: diagnose and verify the fix"]
    Debug --> Firmware
    Build -->|Approved hardware test| Bench["Verify behavior on the target board"]
    Bench -->|Issue found| Debug
    Bench -->|Pass| Validated["Hardware-validated FPOC firmware"]
    MCP["Optional MCP integrations"] -. ChipDocs .-> Fit
    MCP -. MCUXpresso tools .-> Firmware
    MCP -. J-Link with hardware authorization .-> Debug
```

The workbench accepts a compatible MCUXpresso west workspace. Choose an existing workspace or get the SDK for your target. [NXP SDK Builder](https://mcuxpresso.nxp.com/) · [MCUXpresso west manifests](https://github.com/nxp-mcuxpresso/mcuxsdk-manifests)

## Choose a starting point

| Your goal | What you need | Start here |
| --- | --- | --- |
| Try the CLI | uv, Python 3.11 or newer, dependency access | [Smoke test](#install-and-verify-the-workbench) |
| Build the MCXN947 UART example | MCUXpresso SDK, west, CMake, Ninja, Git and Arm GNU | [First build](#build-your-first-firmware) |
| Start your own project | A working SDK installation and the intended behavior | [Agent prompts](#work-with-an-agent) or [project brief](#describe-a-new-project) |
| Check exact package balls and clocks | Included Board Migrator data | [NXP checks](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.11.0/FPOC/docs/ADVANCED.md#check-pins-clocks-and-wiring) |
| Generate candidate pin and clock files | Config Tools with the correct device and board data | [Code generation](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.11.0/FPOC/docs/ADVANCED.md#generate-and-review-configuration-files) |
| Drive a 720 × 1280 display | RT1170 EVKB, M7, RK055MHD091 and suitable board power | [Display pilot](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.11.0/FPOC/docs/ADVANCED.md#run-the-rt1170-display-example) |

The command line works independently of the agent. Firmware builds run locally. No board connection is needed until you decide to test on hardware.

## Install and verify the workbench

The following CLI instructions are optional. After the agent sets up the workspace, `python run.py` can replace the prefix `uv run --locked fpoc` in all firmware examples, including machines without a global uv.

For a smoke test without a firmware SDK or board, use the following commands from the extracted workspace. Keep all hidden folders and the vendor directory in place.

```sh
uv sync --locked
uv run --locked fpoc doctor
```

`doctor` reports the tools it can find and whether an SDK is configured.

**Host coverage.** Development and firmware validation used Linux x86-64. PowerShell examples are included for Windows users. Windows builds and hardware access have not been validated. See [validation history](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.11.0/FPOC/docs/VALIDATION.md) for the specific compiler, SDK and hardware used.

## Configure a build machine

Use an existing [MCUXpresso SDK west workspace](https://github.com/nxp-mcuxpresso/mcuxsdk-manifests) with the required board examples, device drivers, CMSIS and components. The included briefs require **SDK 26.09.00**. For a new machine, follow the [SDK installation instructions](https://mcuxpresso.nxp.com/mcuxsdk/latest/html/gsd/installation.html) for your release, install the SDK's Python requirements in its own environment and verify the vendor hello_world example. An IDE-only SDK ZIP may lack the west layout or example sources.

Run the guided setup once.

```sh
uv run --locked fpoc setup
uv run --locked fpoc doctor
```

| Setup prompt | What to enter | Example |
| --- | --- | --- |
| SDK workspace | Directory containing mcuxsdk, or mcuxsdk itself with MCUX_VERSION and examples/ | `C:/NXP/sdk` or `/opt/nxp/sdk` |
| Folder containing west | The SDK Python environment's executable directory | `C:/NXP/sdk-venv/Scripts` or `/opt/nxp/sdk-venv/bin` |
| Arm GNU root | Parent of the bin directory containing arm-none-eabi-gcc | `C:/NXP/arm-gnu` or `/opt/arm-gnu` |

On first setup, press Enter for tools already on PATH. The command indexes the SDK and saves paths in `.fpoc/paths.json`. Check that `doctor` finds the expected SDK, west, arm-none-eabi-gcc, CMake, Ninja and Git. The next CLI call reads the saved paths.

For scripted provisioning or a dedicated document directory, use `fpoc configure`. Include all desired paths each time because this command replaces the saved settings.

```powershell
uv run --locked fpoc configure --sdk C:/NXP/sdk --west-bin C:/NXP/sdk-venv/Scripts --armgcc C:/NXP/arm-gnu --docs C:/NXP/approved-docs
```

```sh
uv run --locked fpoc configure --sdk /opt/nxp/sdk --west-bin /opt/nxp/sdk-venv/bin --armgcc /opt/arm-gnu
```

Environment variables `FPOC_SDK`, `FPOC_WEST_BIN`, `ARMGCC_DIR` and `FPOC_DOCS` take precedence. Use `uv run --locked fpoc index` after SDK updates. See [setup and client configuration](docs/SETUP.md) for working-directory overrides.

### Choose the SDK for each FPOC

The agent asks which SDK release and workspace to use, even if setup found one. Choose a local workspace or visit [NXP SDK Builder](https://mcuxpresso.nxp.com/). Extract downloads first. IDE-only packages may lack west support. For a compatible checkout use [NXP's west manifests](https://github.com/nxp-mcuxpresso/mcuxsdk-manifests) or ask fpoc-installer for help.

Replace `"PATH"` in CLI examples with the selected west workspace or its mcuxsdk directory. Use the same `--sdk "PATH"` for check and init. The CLI validates the release, board, core and example before creating firmware. New projects share the selected read-only SDK. Each project records its absolute workspace path, release, west manifest digest and attachment ID in `output/NAME/sdk.json`. Keep the workspace accessible. Firmware, logs and build products stay under `output/NAME/`.

Existing projects with `output/NAME/sdk/` continue using that snapshot. For a project with neither attachment, run `python run.py attach-sdk NAME --sdk "PATH"`. To reconnect a moved shared workspace or accept a reviewed manifest change, add `--replace` and rebuild. Reattachment invalidates prior builds and bench evidence. Use a new project for a different release.

Run `python run.py index --project NAME` before discovery, then add `--project NAME` to `find` and `cite sdk` to use the same SDK as the build. Refresh the index when switching SDKs.

FPOC checks the SDK release, West configuration and manifest directory. It verifies the recorded board sources and headers, project inputs and ELF files when checking a build. Unrelated SDK edits leave builds and bench evidence current. Same-version edits to drivers, middleware or build scripts outside those checks can go undetected. If you change a dependency in place, rebuild affected projects and repeat any required bench checks. Changes to the West configuration or manifest directory require explicit reattachment.

Keep releases in separate trusted workspaces. FPOC disables Python bytecode writes for West and uses project build directories. For filesystem enforcement, mount the SDK read-only or grant read-only access to the build account.

## Build your first firmware

This exercise uses the FRDM-MCXN947 Cortex-M33 core 0 and the SDK polling example. The intended behavior is to echo characters on the MCU-Link virtual COM port. External UART wiring is unnecessary for this example.

```sh
uv run --locked fpoc find frdmmcxn947@cm33_core0 "lpuart polling" --limit 2
uv run --locked fpoc check examples/mcx-uart.json --sdk "PATH"
uv run --locked fpoc init examples/mcx-uart.json --sdk "PATH"
uv run --locked fpoc build mcx-uart
uv run --locked fpoc status mcx-uart
```

1. **Find** should return a matching example with `local_cmake: true`. Metadata alone cannot establish that all required sources are installed.
2. **Check** should report `blocked: false` and list P1_8 and P1_9 with ALT2. Resolve any errors. A request to confirm the physical revision is expected.
3. **Init** creates `output/mcx-uart/` once. Inspect [the input brief](examples/mcx-uart.json) and the copied application at `output/mcx-uart/firmware/main/main.c`.
4. **Build** runs west and emits `output/mcx-uart/build/main.elf`. The detailed log stays in `build/main.log` inside that project.
5. **Status** should report `build: current` and the selected board sources. This confirms the recorded build inputs. Signal routing and hardware behavior still need bench verification.

To change the application, edit the generated source, run build again, then check status. When returning to a project, start with status. The workbench refuses to initialize an existing project a second time.

## Work with an agent

Open the extracted workspace and ask your agent to read AGENTS.md. Check the [client guide](docs/CLIENTS.md) if the skills do not appear. These prompts work without a vendor-specific slash command.

**Create a project**

> Use the nxp-fpoc skill. Create a new project called uart-demo for FRDM-MCXN947 core 0 with SDK 26.09.00. Echo received characters on the MCU-Link VCOM. Start with the polling example. Check console ownership, package, pins and clock source. Build locally and show the ELF path and open hardware questions. Leave the board unprogrammed.

**Adapt a working application**

> Use the nxp-fpoc skill. Resume uart-demo. Keep the current pins and baud rate. Buffer a line of up to 64 bytes and echo it on carriage return. Handle overflow without writing beyond the buffer. Build the result and explain how to exercise the boundary case.

**Investigate a proposed route**

> Use the fpoc-fit skill. Check whether P1_16 and P1_17 are suitable for my FRDM-MCXN947 application. Use the registered package database and revision C schematic. Inspect U6 and R55/R56, flag missing population evidence and leave the route unresolved if the drawing alone cannot confirm it.

Keep the exact board variant, core, SDK release, attached hardware and intended observable behavior in the request. Explicitly state whether programming is authorized. A build request alone leaves hardware unchanged.

## Architecture

```mermaid
flowchart TD
    User["FAE"] --> Agent["Coding agent and five skills"]
    User --> CLI["FPOC CLI"]
    Agent --> CLI
    Agent -. optional .-> MCP["ChipDocs • MCUXpresso tools • J-Link"]
    subgraph Workspace["FPOC Workbench"]
        CLI --> Setup["install.py and workspace paths"]
        CLI --> Check["Board, pin and clock checks"]
        CLI --> Project["Project brief and firmware"]
        Check -->|validated seed| Project
        subgraph Vendor["Selected NXP files verified against vendor/files.json"]
            Installer["installer • probes and guide"]
            Pins["pin-clock-config • validators and generation"]
            Tables["375 device tables • 39 board profiles • 33 templates"]
            Inputs["board-inputs • PDF, netlist and BOM parsers"]
            Pins --> Tables
        end
        Setup --> Installer
        Check --> Pins
        Check --> Inputs
    end
    Setup --> SDK["Selected MCUXpresso west workspace"]
    SDK --> Check
    Project --> SDKRef["Validated shared SDK reference"]
    SDKRef --> Build
    Documents["Approved board documents"] --> Inputs
    Pins -. optional .-> CT["Config Tools and processor data"]
    CT --> Review["Candidate files for manual review"]
    Project --> Build["west, CMake, Ninja and Arm GNU"]
    Build --> ELF["ELF, log and build record"]
    ELF -. authorized programming .-> Board["Physical board"]
```

[View the retained file inventory](vendor/files.json). The installer checks dependencies, the board checker compares the requested routes with SDK and NXP data, and the build records the actual SDK sources selected. Config Tools candidates stay separate until reviewed.

The agent selects and adapts firmware. The Python commands perform repeatable checks and builds. Every project has a JSON brief on disk, so another engineer can inspect the assumptions or continue from a known build.

### Skills

| Skill | Responsibility | Typical result |
| --- | --- | --- |
| [fpoc-installer](.agents/skills/fpoc-installer/SKILL.md) | Check dependencies and configure the approved tools | A configured workspace and explicit pending client checks |
| [nxp-fpoc](.agents/skills/nxp-fpoc/SKILL.md) | Start or resume the request and decide which specialist skill to load | Project goal, target and next action |
| [fpoc-fit](.agents/skills/fpoc-fit/SKILL.md) | Check SDK support, board, package, mux, clocks and shared resources | A supported seed and unresolved hardware questions |
| [fpoc-firmware](.agents/skills/fpoc-firmware/SKILL.md) | Adapt drivers, preserve initialization and build incrementally | Editable firmware, ELF and logs |
| [fpoc-debug](.agents/skills/fpoc-debug/SKILL.md) | Isolate the first failure in a build, boot path, fault or peripheral | A focused diagnostic and a verification step |

### Board Migrator MCP integrations

The firmware skills invoke the workbench CLI directly. The optional integrations follow section 5 of the Board Migrator 1.0.0 installation guide. Use the following servers only when available and authorized.

| Server | Role | How it becomes available |
| --- | --- | --- |
| `chipdocs` | Verify NXP documentation and hardware facts | Per-user OAuth at the shared NXP endpoint in [.codex/config.toml](.codex/config.toml) or [.mcp.json](.mcp.json) |
| `mcuxpresso-tools` | Discover SDKs, toolchains and examples, inspect linker scripts and images | MCUXpresso for VS Code in a client that exposes its tools |
| `jlink` | Authorized probe access, flash verification and runtime debugging | J-Link MCP extension or its installed Node.js entry point, with a supported probe backend |

See [installation and client setup](docs/SETUP.md#board-migrator-mcp-integrations) for host-specific configuration. All three are optional for local firmware builds. Pin and clock generation uses Board Migrator's local script and Config Tools. The build calls west directly so diagnostics stay in the project log.

### How a build is checked

| Stage | Implementation | What it verifies |
| --- | --- | --- |
| Discover | [catalog.py](fpoc/catalog.py), [environment.py](fpoc/environment.py) | Local paths and cached example metadata under `.fpoc/` |
| Specify | [project.py](fpoc/project.py) | Typed brief, unique roles, project naming and input fingerprint |
| Check the port | [board.py](fpoc/board.py), [nxp.py](fpoc/nxp.py), [_vendor.py](fpoc/_vendor.py) | SDK board, literal PinMux calls, resource conflicts and any requested NXP database checks |
| Attach SDK | [sdk.py](fpoc/sdk.py) | Validate the west workspace, release and board port and record the SDK reference |
| Seed | [seeds.py](fpoc/seeds.py) | Supported example layout, source license marker and separate application directory |
| Compile | [build.py](fpoc/build.py) | Toolchain, actual board C sources in compile_commands.json and hashes of reviewed headers and ELF |
| Resume | [evidence.py](fpoc/evidence.py) | Latest recorded inputs, image identity and optional serial evidence |

**Keeping context small.** The catalog caches SDK metadata. Search for two or three candidates, inspect one pad or one function at a time, and keep full compiler logs on disk. Put routing decisions, source references and the next open question in a short project NOTES.md. Resume from the brief and status instead of loading the SDK or the full conversation. Token savings depend on the task and agent.

## Describe a new project

Create a `briefs/` directory and save the following as `briefs/uart-demo.json`. This is a complete brief for the same SDK port with a fresh project name.

```json
{
  "name": "uart-demo",
  "goal": "Echo each received byte on the MCU-Link serial connection.",
  "sdk": "26.09.00",
  "targets": [{
    "role": "main",
    "board": "frdmmcxn947@cm33_core0",
    "board_name": "FRDM-MCXN947",
    "config": "debug",
    "seed": "driver_examples/lpuart/polling",
    "package_id": "MCXN947VDF",
    "resources": {"VCOM": ["LPUART4", "P1_8", "P1_9"]},
    "seed_pins": {"P1_8": "ALT2", "P1_9": "ALT2"}
  }],
  "wiring": "On-board MCU-Link VCOM only."
}
```

| Field | How to choose it |
| --- | --- |
| name, role | Short lowercase identifiers. Use a unique role for each physical board in the project. |
| sdk, board, config | Match the installed release, exact SDK board identifier, core suffix and supported Arm GCC memory configuration. |
| board_name, package_id | Compare with BOARD_NAME and the SDK pin configuration. Check the real board variant independently. |
| seed | Use the example directory relative to SDK examples/. The default starter uses the hello_world board port. |
| resources | Assign exclusive pads, peripheral instances, DMA channels and timers to their owners. Include the debug console. |
| seed_pins | Specify literal settings expected in the SDK example. These assertions do not reroute signals. |
| revision, review | Record actual hardware revision, schematic sheet and jumper or link decisions on the target after inspection. |
| nxp | Optionally require exact part, peripheral signals, clock targets or direct net endpoints. See the [checked example](examples/mcx-checked.json). |

```sh
uv run --locked fpoc check briefs/uart-demo.json --sdk "PATH"
uv run --locked fpoc init briefs/uart-demo.json --sdk "PATH"
uv run --locked fpoc build uart-demo
uv run --locked fpoc status uart-demo
```

After init the active brief is **output/uart-demo/brief.json**. Keep the original as a template. Change the goal and implement the behavior in the project source. The goal field describes the intended behavior to the agent. The CLI alone copies or creates a starter. Changing the seed after init does not regenerate firmware. Use a new name when switching board ports.

Automatic import supports selected single-C-file BSD-3-Clause driver examples with a recognized CMake pattern. For complex middleware, multicore startup or a custom PCB, start with a working port and integrate the additional code explicitly. Inspect the full schema with `uv run --locked fpoc schema`.

### Workspace layout

```text
FPOC-Workbench/
├── START-HERE.md          Three messages for the coding agent
├── run.py                 Local CLI after dependency setup
├── AGENTS.md              Shared instructions
├── install.py             Portable setup and agent export
├── vendor/                Verified components, licenses and file manifest
│   ├── installer/         NXP probes and installation guidance
│   ├── pin-clock-config/  Generator, validators, device data and templates
│   └── board-inputs/      Schematic, BOM and netlist parsers
├── .agents/skills/        Five shared skills and their descriptors
├── .verorules/skills/     Vero Coder project skills
├── .codex/config.toml     Optional ChipDocs endpoint for Codex
├── .mcp.json              ChipDocs endpoint for compatible clients
├── fpoc/                  Python commands, board checks and C starters
├── examples/              Reusable project briefs
├── docs/                  Installation and client setup guides
├── .fpoc/                 Local tool paths and indexes
├── briefs/                Local project requests
└── output/uart-demo/
    ├── brief.json         Active project specification
    ├── firmware/main/     Editable C and build configuration
    ├── generated/main/    Optional Config Tools candidate
    └── build/             main.elf, main.log and build.json
```

The last three top-level directories are local and ignored by Git. Back up projects independently before replacing a workspace.

## Advanced guides on GitHub

- [Pin, clock and wiring checks, Config Tools and the RT1170 display example](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.11.0/FPOC/docs/ADVANCED.md)
- [RT1170 hardware bring-up and preview](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.11.0/FPOC/docs/RT1170.md)
- [Bench evidence and firmware handoff](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.11.0/FPOC/docs/BENCH.md)

## Troubleshooting

| Symptom | Next check |
| --- | --- |
| No skills or CLI commands | Open the folder containing pyproject.toml. Confirm workspace trust and that the client can find uv. Run the CLI smoke test again. |
| SDK not found or wrong version | Run setup again. Check environment overrides and the MCUX_VERSION file. |
| Search finds metadata only | Check local_cmake. Install the relevant SDK example, device and component repositories and rerun index. |
| Wrong board or core | Verify EVK, EVKB or EVKC and use the full target returned by find. Check the selected Arm GCC configuration. |
| Project already exists | Resume with status and edit output/NAME. Use a new name for a separate experiment. |
| Build failed | Open output/NAME/build/ROLE.log at the first compiler or linker error. Verify the SDK example independently. |
| Build is stale | Review changes to the brief, application, SDK port or ELF, then rebuild. |
| NXP data missing | Run fpoc nxp. Restore vendor/ from a clean release if verification fails. For live generation, verify the matching Config Tools data cache. |
| Schematic excerpt missing | Install pdftotext for cite, check physical page numbers and inspect scanned drawings visually. |

## Maintenance and data handling

Use an approved agent and only approved document roots. A client may forward local tool results to its model. Keep credentials, customer code, board files, probe identities and backups outside the distributed package. Selected NXP scripts and data are included under the NXP terms. SDKs, compilers, Config Tools processor models, and customer schematics are provided separately.

To upgrade, extract into a fresh directory, register local paths and check a copy of the active project before retiring the previous workspace. The release ZIP contains the firmware workflow, examples, setup guides and required NXP files. Developer tests, fixtures and packaging tools live in the [GitHub source tree](https://github.com/dgex/NXP_FPOC_Tool/tree/main/FPOC). From the Git checkout, run the following in `FPOC/` to test changes and rebuild the ZIP.

```sh
uv run --locked --dev pytest -q
uv run --locked --dev ruff check fpoc tests tools
uv run --locked python tools/package.py
```

The builder writes a ZIP and SHA-256 file to `dist/`. Update [the file list](https://github.com/dgex/NXP_FPOC_Tool/blob/main/FPOC/tools/package-files.txt) when adding distributable files. SDK-specific tests skip when the SDK is unavailable. Preserve the NXP notice, agreement, addendum and software inventory with every copy. Optional serial validation and individual firmware handoff use [separate commands](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.11.0/FPOC/docs/BENCH.md).

The design draws on [NXP Board Migrator](https://community.nxp.com/t5/Agentic-AI-Development/Getting-Started-with-Board-Migrator-Port-Your-Firmware-to-an-NXP/ta-p/2434886/jump-to/first-unread-message) and the [FRDM-MCXN947 UART routing example](https://github.com/dgex/FPOC_Benchmark/blob/main/docs/UART_PIN_ROUTE.md). This is an independent FAE workbench.
