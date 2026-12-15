# NXP FPOC Tool: FPOC Workbench for MCX and i.MX RT

[Download the ZIP](https://github.com/dgex/NXP_FPOC_Tool/releases/download/fpoc-v0.13.2/FPOC-Workbench-0.13.2.zip) · [Release and SHA-256](https://github.com/dgex/NXP_FPOC_Tool/releases/tag/fpoc-v0.13.2) · [Install](#part-1-install-the-workbench-once-per-computer) · [Create a project](#part-2-create-and-build-your-first-fpoc) · [CLI reference](#use-the-cli-without-an-agent) · [Architecture](#architecture) · [Troubleshooting](#troubleshooting)

**FPOC Workbench helps field application engineers turn a customer use case into a checked firmware build on an NXP evaluation kit, such as an EVK or FRDM board.** FPOC stands for fast proof of concept. You describe the demo to an AI coding agent. The agent picks a starting example from the MCUXpresso SDK and adapts it. A local command-line tool checks the board, pins and clocks, builds the firmware and records what was built.

One ZIP contains everything FPOC needs: the command-line tool, five agent skills and the selected NXP Board Migrator components. You install the MCUXpresso SDK and the build tools separately. The installer helps you with that.

> **NXP license notice.** The included NXP software is provided under the [NXP Online Code Hosting Software License Agreement](FPOC/vendor/LICENSE.txt) and [AI Addendum](FPOC/vendor/LICENSE_ADDENDUM.txt). By receiving or using the software you enter into that agreement with NXP. Read [the notice](FPOC/NXP-NOTICE.md) and both documents before proceeding. Use only for authorized systems.

> **Using Git instead of the ZIP?** The workbench lives in the [FPOC/](FPOC/) folder of this repository. Open `FPOC/` as your workspace and follow the same steps. Keep project settings, customer data, credentials, board backups and firmware output out of the repository.

## Contents

1. [How FPOC works](#how-fpoc-works)
2. [Before you start](#before-you-start)
3. [Part 1: Install the workbench (once per computer)](#part-1-install-the-workbench-once-per-computer)
4. [Part 2: Create and build your first FPOC](#part-2-create-and-build-your-first-fpoc)
5. [Part 3: Everyday use](#part-3-everyday-use)
6. [Use the CLI without an agent](#use-the-cli-without-an-agent)
7. [Architecture](#architecture)
8. [Troubleshooting](#troubleshooting)
9. [Maintenance and data handling](#maintenance-and-data-handling)

## How FPOC works

You do the setup **once per computer**. After that, every new FPOC follows the same short path, in its own project folder.

```mermaid
flowchart LR
    subgraph Once["Once per computer"]
        direction TB
        A["1. Download and verify the ZIP"] --> B["2. Extract it and open it in your coding agent"]
        B --> C["3. Install the five skills"]
        C --> D["4. Set up the SDK and build tools"]
    end
    subgraph Each["For every FPOC"]
        direction TB
        E["5. Create a project"] --> F["6. Add EVK, display and extension documents"]
        F --> G["7. Check board, pins and clocks"]
        G --> H["8. Adapt and build the firmware"]
        H --> I["9. Test on the EVK, only when you approve"]
    end
    Once --> Each
```

Three parts work together. Each has a clear job.

| Who | What it does | Example |
| --- | --- | --- |
| **You** | Describe the demo, choose the SDK and EVK, approve installs, the build plan and hardware access | "Show a test pattern on the RT1170 EVKB display" |
| **The coding agent and the five skills** | Make the choices: which example to start from, what code to write, which check to run next | Picks the MIPI display example and adapts it |
| **The FPOC command-line tool (CLI)** | Does the repeatable work the same way every time: setup checks, pin and clock checks, project creation, builds and build records | `check` reports a pin conflict with the file and line |

The agent decides. The CLI checks and records. Nothing is installed, and no board is programmed, without your approval.

## Before you start

| You need | Details |
| --- | --- |
| A computer | Linux x86-64 is validated. Windows PowerShell examples are included, but Windows builds and hardware access are not validated yet. |
| Python 3.11 or newer | Check with `python --version` (or `python3 --version`). |
| A coding agent with file and terminal access | GitHub Copilot, Vero Coder, Codex, Claude Code or Gemini CLI. See [agent setup](FPOC/docs/CLIENTS.md). |
| Disk space and network | About 2 GiB for the MCX and i.MX RT SDK subset, plus room for builds. First-time setup downloads files. |
| An NXP evaluation kit and its probe | Only for the final test. You can install, check and build without a board, probe, ChipDocs login or Config Tools. |
| For hardware tests: the J-Link MCP setup | The agent programs and debugs the EVK only through the **jlink MCP server**. It needs [Node.js](https://nodejs.org/en/download) 18 or newer, the [SEGGER J-Link software](https://www.segger.com/downloads/jlink/) and the [J-Link MCP extension](https://marketplace.visualstudio.com/items?itemName=Klievan.jlink-mcp) for VS Code. See [Step 6](#step-6-set-up-the-sdk-and-build-tools). |

## Part 1: Install the workbench (once per computer)

```mermaid
flowchart TD
    S1["Step 1: Download the ZIP and its SHA-256 file"] --> S2{"Checksum matches?"}
    S2 -->|No| S1b["Download it again. Do not use the file."]
    S2 -->|Yes| S3["Step 2: Extract to a short, writable folder"]
    S3 --> S4["Step 3: Read the NXP notice and license"]
    S4 --> S5["Step 4: Open the FPOC-Workbench folder in your coding agent"]
    S5 --> S6["Step 5: Ask the agent to install the five skills"]
    S6 --> S7["Step 6: Ask fpoc-installer to check your computer"]
    S7 --> S8["The agent shows a plan: what is installed, what is missing, what it would download"]
    S8 --> S9{"You approve?"}
    S9 -->|Change it| S8
    S9 -->|Yes| S10["The agent installs the approved items"]
    S10 --> S11["Step 7: Verify the installation"]
    S11 --> Done(["Ready to create projects"])
```

### Step 1: Download and verify the ZIP

1. Open the [0.13.2 release](https://github.com/dgex/NXP_FPOC_Tool/releases/tag/fpoc-v0.13.2).
2. Under **Assets**, download **FPOC-Workbench-0.13.2.zip** and **FPOC-Workbench-0.13.2.zip.sha256**. Do not use the "Source code" archives: they contain the developer repository, not the package.
3. Check that the download is complete and unchanged. Run the command for your system in the download folder.

   Linux:

   ```sh
   sha256sum -c FPOC-Workbench-0.13.2.zip.sha256
   ```

   macOS:

   ```sh
   shasum -a 256 -c FPOC-Workbench-0.13.2.zip.sha256
   ```

   Windows PowerShell (compare the printed hash with the one in the `.sha256` file):

   ```powershell
   (Get-FileHash .\FPOC-Workbench-0.13.2.zip -Algorithm SHA256).Hash
   ```

   On Linux and macOS you should see `FPOC-Workbench-0.13.2.zip: OK`. If the check fails, download the ZIP again.

### Step 2: Extract the ZIP

Extract the whole ZIP into a short folder that you can write to and plan to keep, for example `~/NXP-FPOC/` or `C:/NXP/`. Keep the hidden folders such as `.agents/` and `.verorules/`. Your agent finds the skills there.

You get one folder, `FPOC-Workbench/`. This is the **toolkit**. All your projects share it.

```text
FPOC-Workbench/
├── START-HERE.md       The three messages to send to your agent
├── AGENTS.md           Instructions every agent reads
├── install.py          Setup: skills, SDK and build tools
├── run.py              The FPOC CLI (after setup)
├── .agents/skills/     The five skills (Copilot, Codex, Claude Code)
├── .verorules/skills/  The same skills for Vero Coder
├── fpoc/               The CLI's Python code and C starters
├── vendor/             NXP components, licenses and file inventory
├── examples/           Ready-made project briefs
└── docs/               Install, agent and workspace guides
```

### Step 3: Read the license

Read [NXP-NOTICE.md](FPOC/NXP-NOTICE.md), the [license agreement](FPOC/vendor/LICENSE.txt) and the [AI addendum](FPOC/vendor/LICENSE_ADDENDUM.txt) before you go on.

### Step 4: Open the toolkit in your coding agent

Open the `FPOC-Workbench/` folder itself (the one that contains `AGENTS.md` and `install.py`) as the workspace in your agent. Opening the parent folder can stop the agent from finding the skills. Trust the workspace if your agent asks.

### Step 5: Install the five skills

Send this message in the agent chat:

> Install the five FPOC skills for this workspace. Follow stage 1 of START-HERE.md and stop before installing dependencies.

The agent checks that the five skills are present where your agent expects them. For Claude Code it copies them into `.claude/skills/`. Reload the workspace if the agent asks. Your agent's skill list should now show:

| Skill | When it is used |
| --- | --- |
| `fpoc-installer` | Setting up the SDK and build tools |
| `nxp-fpoc` | The entry point: creating or resuming a project |
| `fpoc-fit` | Checking the board, pins, clocks and shared resources |
| `fpoc-firmware` | Adapting and building the firmware |
| `fpoc-debug` | Finding the first failure in a build, boot or peripheral |

If your agent has no skill picker, just name the skill in your message ("use fpoc-installer"). See [agent setup](FPOC/docs/CLIENTS.md) for each agent.

### Step 6: Set up the SDK and build tools

Send this message:

> Use fpoc-installer. Check my computer and show me what is already installed, what is missing and what you propose to download. Apply the setup I approve, then verify it.

The agent runs the checks and shows you a plan. **Nothing changes until you approve it.** The plan depends on what you already have:

```mermaid
flowchart TD
    Q1{"Do you already have an MCUXpresso SDK<br/>as a west workspace?"}
    Q1 -->|Yes| R1["Tell the agent where it is.<br/>The installer reuses it read-only."]
    Q1 -->|No| R2["The installer proposes to download<br/>the MCX and i.MX RT SDK subset, about 2 GiB"]
    R1 --> Q2{"Are west, CMake, Ninja, Git and<br/>Arm GNU installed?"}
    R2 --> Q2
    Q2 -->|Yes| R3["The installer registers their paths"]
    Q2 -->|"No, on Windows"| R4["The installer proposes the missing packages<br/>through the MCUXpresso Installer"]
    Q2 -->|"No, on Linux or macOS"| R5["Install them from your approved packages,<br/>then run the check again"]
    R3 --> OK(["Setup verified"])
    R4 --> OK
    R5 --> Q2
```

Good to know:

- An **IDE-only SDK ZIP** may not work. FPOC needs a west workspace with the examples. Get one from [NXP SDK Builder](https://mcuxpresso.nxp.com/) or the [MCUXpresso west manifests](https://github.com/nxp-mcuxpresso/mcuxsdk-manifests).
- A downloaded SDK goes into `.local/fpoc-sdk/`. An existing SDK is never overwritten.
- The installer never accepts licenses, signs in, changes your global PATH or touches a board. Handle administrator and sign-in prompts yourself.
- ChipDocs and MCUXpresso tools for VS Code are optional. See [MCP integrations](#mcp-integrations).

Prefer the terminal? See [manual installation](FPOC/docs/INSTALL.md).

#### If you will test on an EVK: set up J-Link

As in Board Migrator, the agent programs and debugs the EVK **only** through the jlink MCP server. In Vero Coder and GitHub Copilot, the J-Link MCP extension for VS Code provides that server. No other MCP settings are needed. Tell fpoc-installer you plan hardware tests and it adds these to the plan:

1. Install **Node.js 18 or newer** and the **SEGGER J-Link software**. On a Windows work laptop the MCUXpresso Installer can supply J-Link.
2. Install the **J-Link MCP extension** from the [Marketplace](https://marketplace.visualstudio.com/items?itemName=Klievan.jlink-mcp), or run:

   ```sh
   code --install-extension Klievan.jlink-mcp
   ```

3. If J-Link is in a folder with a version number, such as `C:\Program Files\SEGGER\JLink_V<version>`, set the VS Code setting `jlinkMcp.jlink.installDir` to that folder. The agent can add this one setting for you after you approve.
4. Reload the VS Code window.

```mermaid
flowchart LR
    N["Node.js 18+"] --> E["J-Link MCP extension<br/>in VS Code"]
    S["SEGGER J-Link software"] --> E
    E -->|registers the jlink server| V["Vero Coder"]
    E -->|registers the jlink server| C["GitHub Copilot"]
    V --> P["EVK probe"]
    C --> P
```

Other agents, such as Codex, need a settings entry instead. See [J-Link setup](FPOC/docs/SETUP.md#jlink).

### Step 7: Verify the installation

Ask the agent to "run fpoc doctor and fpoc nxp and explain the result", or run the commands yourself in the toolkit folder:

```sh
python run.py doctor
python run.py nxp
python run.py pin FRDM-MCXN947 P1_8
```

| Command | What you should see |
| --- | --- |
| `doctor` | The SDK path and release, west, arm-none-eabi-gcc, CMake, Ninja and Git |
| `nxp` | 463 verified files, 375 device tables, 39 board profiles and 33 templates |
| `pin FRDM-MCXN947 P1_8` | Pad P1_8 is ball A1, with the signals it can carry |

If you set up J-Link, also ask the agent: "List your jlink tools and run check_setup." It should report the J-Link software as found. With the EVK connected, it also reports the probe.

You are ready. You do not need to repeat Part 1 for new projects.

## Part 2: Create and build your first FPOC

This is what happens during a typical FPOC, from the first message to a build:

```mermaid
sequenceDiagram
    actor You
    participant Agent as Coding agent and skills
    participant CLI as FPOC CLI
    participant SDK as MCUXpresso SDK
    participant EVK as NXP evaluation kit
    You->>Agent: Create a new project called RT1170-Display
    Agent->>CLI: new RT1170-Display
    CLI-->>You: Project folder link
    You->>Agent: Add documents, then ask to start firmware
    Agent->>You: Which SDK release, EVK variant, core and behavior?
    You->>Agent: SDK 26.09.00, MIMXRT1170-EVKB, M7, show a test pattern
    Agent->>CLI: find, pin, trace
    CLI->>SDK: Read examples and pin setup (read-only)
    Agent->>CLI: check the project brief
    CLI-->>Agent: Pass, or blocked with the file and line
    Agent->>You: Build plan: board, pins, behavior and test
    You->>Agent: Approve the plan, or ask for changes
    Agent->>CLI: init, then build
    CLI-->>Agent: ELF, log and build record
    Agent-->>You: Result, ELF path and open hardware questions
    You->>Agent: I approve programming the EVK
    Agent->>EVK: Flash and test through the jlink MCP server
```

### Step 1: Create the project

In the **toolkit** chat, send:

> $nxp-fpoc Create a new project called RT1170-Display.

(If your agent does not use `$` for skills, write "Use the nxp-fpoc skill" instead.)

The agent creates the project and returns a link to its folder. By default it goes in `Projects/RT1170-Display`, next to the toolkit. Name a different parent folder in your message if you want it elsewhere. Open the returned folder as **its own workspace** in your agent. You do all project work from there.

A good layout for several projects:

```text
NXP-FPOC/
├── FPOC-Workbench/        The toolkit, shared by all projects
├── Projects/
│   ├── RT1170-Display/
│   ├── MCXN947-Motor-Control/
│   └── RT595-Audio/
└── Shared/                Optional
    ├── SDKs/              For example 26.09.00/ and 26.03.00/
    ├── Tools/
    └── Library/           Shared datasheets and board documents (set FPOC_DOCS)
```

### Step 2: Add the EVK documents

Each project has the same folders. Put your files in the right place so the agent and the CLI can find them:

```text
RT1170-Display/
├── hardware/
│   ├── board/             EVK schematic, netlist and BOM
│   ├── display/           Display panel documents
│   ├── extensions/        Extension or shield board documents
│   └── wiring/            Cable and connector mappings
├── documents/             Reference manual, datasheets, errata, application notes
├── hardware.yaml          EVK and add-on revisions, connector mapping
├── PROJECT.md             Decisions and open questions
├── AGENTS.md              Project instructions for the agent
├── firmware/main/         Created at init: your editable firmware
├── build/                 Created at build: main.elf and build.json
└── logs/                  Created at build: full compiler output
```

Then record the exact hardware in `hardware.yaml`. Use the revision and connector names printed on your board and schematic. The variant matters: EVK, EVKB and EVKC can route pins differently.

```yaml
board: {model: MIMXRT1170-EVKB, revision: REV}
display: {model: RK055MHD091}
connections:
  - {from: MIMXRT1170-EVKB.CONNECTOR, to: RK055MHD091.CONNECTOR}
documentation:
  mode: local-preferred
```

The agent searches your local files first. With ChipDocs signed in, it can also check NXP documentation. See the [workspace guide](FPOC/docs/WORKSPACES.md) for more options.

### Step 3: Start the firmware

In the **project** chat, send:

> Use nxp-fpoc to start firmware for this project. Review my local documents, confirm the SDK release and workspace with me, check the wiring, then build the demo. Leave the board unprogrammed.

The agent always asks before it starts:

- **Which SDK release and workspace** to use (even if setup found one). The project uses it read-only.
- **The exact EVK variant and core**, for example MIMXRT1170-EVKB, Cortex-M7.
- **What the demo should do** and what is connected (display, extension board, cables).

Answer in one message. The more exact you are, the fewer questions follow.

### Step 4: The pin and clock check

Before writing code, the agent uses the `fpoc-fit` skill and the CLI to check that the plan can work on this EVK:

```mermaid
flowchart TD
    Brief["Project brief<br/>board, core, example, pins"] --> C1["SDK supports this<br/>exact board and core?"]
    C1 --> C2["Read the real pin setup<br/>calls in the SDK example"]
    C2 --> C3["Look for conflicts: same pad twice,<br/>shared DMA or timer, debug console"]
    C3 --> C4["Compare with NXP device tables<br/>and your schematics"]
    C4 --> R{"Result"}
    R -->|Pass| Init["Create the firmware"]
    R -->|Blocked| Fix["Show the file and line,<br/>fix the plan, check again"]
    Fix --> C1
```

A **blocked** result is good news: the problem was found on your desk, not after hours on the bench. The agent also lists what it cannot prove from documents alone, such as a jumper setting. Confirm those on the real EVK.

### Step 5: Build the firmware

```mermaid
flowchart TD
    Init["init: copy the starting example<br/>into firmware/main/"] --> Edit["fpoc-firmware: adapt the code"]
    Edit --> Build["build: west, CMake, Ninja, Arm GNU"]
    Build --> OK{"Build passes?"}
    OK -->|No| Debug["fpoc-debug: find the first error<br/>in logs/main.log"]
    Debug --> Edit
    OK -->|Yes| Rec["ELF in build/, log in logs/,<br/>record in build/build.json"]
    Rec --> Status["status: build is current"]
```

When the build passes, the agent tells you:

| Result | Where |
| --- | --- |
| Firmware image | `build/main.elf` |
| Full compiler output | `logs/main.log` |
| Build record (SDK files used, header and ELF hashes) | `build/build.json` |
| Decisions and open questions | `PROJECT.md` |

A build proves the code compiles for this EVK. It does not prove the demo works. That is the next step.

### Step 6: Test on the EVK

Connect the EVK and **tell the agent explicitly** that it may program it, for example:

> The MIMXRT1170-EVKB is connected with the display. I approve programming it. Flash the build and check that the test pattern appears.

Without that approval, the agent does not touch the board. Before programming, it checks that the jlink MCP server is available and sees the probe:

```mermaid
flowchart TD
    Ask{"Agent asks: Ready,<br/>or Skip hardware testing?"}
    Ask -->|Skip| BuildOnly(["Build-only result.<br/>Runtime check reported as not done."])
    Ask -->|Ready| J{"Does the agent have<br/>the jlink MCP server?"}
    J -->|No| Setup["Agent stops hardware work and offers<br/>to complete the J-Link setup"]
    Setup --> BuildOnly
    J -->|Yes| P{"Does check_setup<br/>see the probe?"}
    P -->|No| Check["Check the USB cable, probe drivers<br/>and probe type, then try again"]
    Check --> P
    P -->|Yes| Flash["Flash through jlink, verify readback,<br/>then check the behavior"]
```

There is no fallback: the agent never runs JLinkExe, LinkServer, pyOCD or other flashing tools itself. Many FRDM boards and EVKs have an on-board **MCU-Link** probe instead of a SEGGER J-Link. The jlink MCP server drives it through its OpenOCD backend (`PROBE_TYPE=openocd`), which needs OpenOCD, is marked beta and has no RTT. For full support, switch the MCU-Link to J-Link firmware or use a SEGGER J-Link.

If something fails on the bench, the agent uses `fpoc-debug` to find the first failure. See [RT1170 bring-up](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.13.2/FPOC/docs/RT1170.md) and [bench evidence](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.13.2/FPOC/docs/BENCH.md).

## Part 3: Everyday use

### Useful messages

| You want to | Send this in the project chat |
| --- | --- |
| Continue an existing project | "Use nxp-fpoc. Resume this project and show me its status and open questions." |
| Change what the demo does | "Use nxp-fpoc. Keep the current pins. Buffer a line of up to 64 bytes and echo it on carriage return. Build and explain how to test the edge case." |
| Check a pin route | "Use fpoc-fit. Check whether P1_16 and P1_17 are suitable on my FRDM-MCXN947. Use the revision C schematic and flag anything the drawing cannot confirm." |
| Fix a failing build | "Use fpoc-debug. The last build failed. Find the first error and fix it." |
| Start a separate experiment | In the toolkit chat: "$nxp-fpoc Create a new project called RT1170-Display-v2." |

Always include the exact EVK variant, core, SDK release, what is connected and what you expect to see. Say clearly whether programming is allowed. A build request alone never touches the board.

### Rules worth knowing

- **One FPOC per project folder.** Each project has its own brief, firmware, logs and build record, and shares the toolkit, SDK and tools.
- **The SDK is read-only.** Your firmware lives in `firmware/main/`, never in the SDK.
- **One SDK release per project.** To try another release, create a new project. If the SDK folder moves, the agent reattaches it and rebuilds.
- **Changing `hardware.yaml` invalidates the last build.** Rebuild after changing hardware details.
- **Start a returning session with status.** The agent reads `PROJECT.md` and `status` instead of the whole history. This keeps the conversation short and saves tokens.

### Choose a starting point

| Your goal | What you need | Start here |
| --- | --- | --- |
| Try the CLI only | Python 3.11+, uv | [Smoke test](#smoke-test) |
| Build the FRDM-MCXN947 UART example | SDK and build tools | [Build your first firmware](#build-your-first-firmware) |
| Start your own FPOC | SDK and the demo you want | [Part 2](#part-2-create-and-build-your-first-fpoc) |
| Check exact package balls and clocks | Nothing extra: data is included | [Pin and clock checks](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.13.2/FPOC/docs/ADVANCED.md#check-pins-clocks-and-wiring) |
| Generate candidate pin and clock files | NXP Config Tools with device data | [Code generation](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.13.2/FPOC/docs/ADVANCED.md#generate-and-review-configuration-files) |
| Drive a 720 × 1280 display | RT1170 EVKB, M7, RK055MHD091 panel | [Display example](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.13.2/FPOC/docs/ADVANCED.md#run-the-rt1170-display-example) |

## Use the CLI without an agent

The agent runs these commands for you. You can also run them yourself. Use `python run.py COMMAND` in the toolkit or a project folder. Without the agent setup, use `uv run --locked fpoc COMMAND` from the toolkit.

```mermaid
flowchart LR
    subgraph Setup["Setup, once"]
        direction TB
        doctor["doctor"] --- setup["setup or configure"] --- index["index"]
    end
    subgraph Explore["Explore"]
        direction TB
        find["find"] --- pin["pin"] --- trace["trace"] --- cite["cite"]
    end
    subgraph Make["Make the project"]
        direction TB
        check["check"] --> init["init"]
    end
    subgraph Loop["Edit and build"]
        direction TB
        build["build"] --> status["status"]
    end
    Setup --> Explore --> Make --> Loop
    Loop -->|edit firmware| Loop
```

| Command | What it does |
| --- | --- |
| `doctor` | Finds the SDK and tools, and shows what is missing |
| `setup` / `configure` | Saves the SDK, west, Arm GNU and document paths, then indexes the SDK |
| `nxp` | Verifies the included NXP components against `vendor/files.json` |
| `new NAME` | Creates a project workspace |
| `index` | Refreshes the list of SDK examples after an SDK change |
| `find BOARD "QUERY"` | Finds matching SDK examples, for example `find frdmmcxn947@cm33_core0 "lpuart polling"` |
| `pin BOARD PAD` | Shows the package ball and signals for one pad |
| `documents` / `trace` | Registers schematics, netlists and BOMs, then finds nets, parts and pages |
| `cite` | Searches one document or SDK file |
| `library index/status/query/outline/page/cite/check-citations` | Page-indexes project references in `.fpoc/`, then searches and reads them one page at a time and checks cited pages |
| `check BRIEF` | Checks the brief against the SDK board port and NXP data before coding |
| `init BRIEF --sdk PATH` | Records the SDK and copies the starting example into the project |
| `build` | Compiles and records the ELF, log and build record |
| `status` | Shows the firmware state and open issues |
| `attach-sdk --sdk PATH` | Connects an SDK to an existing project (`--replace` for a moved SDK) |
| `generate` | Stages a Config Tools candidate for review (never edits your code) |
| `fault` | Decodes Cortex-M fault registers read through `jlink` and resolves the stacked PC and LR with `--elf` |
| `budget start/flash/check/iteration/status/summary` | Limits each flash and debug loop (5 rounds, 15 minutes, no repeated signature), kept in `debug/` |
| `clock addr` / `clock compare` | Finds `SystemCoreClock` in the ELF, then checks the value read from the board against the brief's `core: true` clock |
| `svd` | Finds the SVD file for the `jlink` server's named register views |
| `quality` | Runs the stub scan, compiler warning gate and build registration check on the current build, with reports in `checks/` |
| `deviations list` / `deviations approve` | Lists guideline deviations in `deviations/ROLE/` and records the user's verbatim approval bound to each record's hash |
| `guidelines` | Joins the NXP embedded C guideline with the project's `guidelines/` files into `checks/effective_guidelines.md` |
| `schema` | Prints the project brief format |

### Smoke test

Without an SDK or a board, run these in the toolkit folder:

```sh
uv sync --locked
uv run --locked fpoc doctor
```

`doctor` lists the tools it finds and whether an SDK is configured.

### Configure a build machine by hand

Run the guided setup once:

```sh
uv run --locked fpoc setup
uv run --locked fpoc doctor
```

| Setup asks for | What to enter | Example |
| --- | --- | --- |
| SDK workspace | The folder containing `mcuxsdk`, or `mcuxsdk` itself | `/opt/nxp/sdk` or `C:/NXP/sdk` |
| Folder containing west | The SDK Python environment's executable folder | `/opt/nxp/sdk-venv/bin` or `C:/NXP/sdk-venv/Scripts` |
| Arm GNU root | The parent of the `bin` folder with `arm-none-eabi-gcc` | `/opt/arm-gnu` or `C:/NXP/arm-gnu` |

Press Enter for tools already on PATH. The paths are saved in `.fpoc/paths.json`. For scripts, use `configure` with every path each time, because it replaces the saved settings:

```sh
uv run --locked fpoc configure --sdk /opt/nxp/sdk --west-bin /opt/nxp/sdk-venv/bin --armgcc /opt/arm-gnu
```

The environment variables `FPOC_SDK`, `FPOC_WEST_BIN`, `ARMGCC_DIR` and `FPOC_DOCS` take precedence. The included examples require **SDK 26.09.00**. See [setup details](FPOC/docs/SETUP.md).

### Build your first firmware

This example uses the **FRDM-MCXN947**, Cortex-M33 core 0, and the SDK UART polling example. It echoes characters on the MCU-Link virtual COM port, so no extra wiring is needed. Replace `"PATH"` with your SDK west workspace.

```sh
uv run --locked fpoc find frdmmcxn947@cm33_core0 "lpuart polling" --limit 2
uv run --locked fpoc check examples/mcx-uart.json --sdk "PATH"
uv run --locked fpoc init examples/mcx-uart.json --sdk "PATH"
uv run --locked fpoc build mcx-uart
uv run --locked fpoc status mcx-uart
```

1. **find** returns a matching example with `local_cmake: true`.
2. **check** reports `blocked: false` and lists P1_8 and P1_9 with ALT2. A request to confirm the physical board revision is expected.
3. **init** creates `output/mcx-uart/` once. The application is in `output/mcx-uart/firmware/main/main.c`. Read [the input brief](FPOC/examples/mcx-uart.json) to see how a project is described.
4. **build** writes `output/mcx-uart/build/main.elf`. The full log stays in `build/main.log`.
5. **status** reports `build: current`. Pin routing and behavior still need a test on the board.

To change the application, edit the source, then run `build` and `status` again. `init` refuses to run twice on the same project. This exercise uses the toolkit's `output/` folder. Projects created with `new` keep the same files in their own workspace.

### Describe a project yourself

A project is described by a short JSON **brief**. The agent writes it for you in `.fpoc/plan.json`. To write one by hand, start from [examples/mcx-uart.json](FPOC/examples/mcx-uart.json):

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
| `name`, `role` | Short lowercase names. Use one role per physical board. |
| `sdk`, `board`, `config` | The installed release, the exact SDK board name with the core, and an Arm GCC build configuration. |
| `board_name`, `package_id` | Compare with BOARD_NAME and the SDK pin setup. Check the real EVK variant. |
| `seed` | The starting example, relative to the SDK `examples/` folder. |
| `resources` | Which pads, peripherals, DMA channels and timers each function owns. Include the debug console. |
| `seed_pins` | The pin settings you expect in the SDK example. They are checks, not changes. |
| `revision`, `review` | The real hardware revision, schematic sheet and jumper decisions, after inspection. |
| `nxp` | Optional exact checks on the part, signals, clocks or nets. See [the checked example](FPOC/examples/mcx-checked.json). |

Run `uv run --locked fpoc schema` for the full format. Automatic import works for selected single-file driver examples. For middleware, multicore or a custom board, start from a working port and add code step by step.

## Architecture

```mermaid
flowchart TD
    User["FAE"] --> Agent["Coding agent and five skills"]
    User --> CLI["FPOC CLI"]
    Agent --> CLI
    Agent -. optional .-> MCP["ChipDocs • MCUXpresso tools"]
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
    Documents["EVK, display and extension documents"] --> Inputs
    Pins -. optional .-> CT["Config Tools and processor data"]
    CT --> Review["Candidate files for manual review"]
    Project --> Build["west, CMake, Ninja and Arm GNU"]
    Build --> ELF["ELF, log and build record"]
    ELF --> JL["jlink MCP server<br/>required for flash and debug"]
    Agent --> JL
    JL -. authorized programming .-> Board["NXP evaluation kit"]
```

The FPOC CLI has four jobs:

1. **Setup and dependency checks.** `install.py` and `doctor` find Python, west, CMake, Ninja, Git, Arm GNU and the SDK. The NXP files in `vendor/` are checked against their inventory before use.
2. **Board, pin and clock checks.** `find`, `pin`, `trace` and `check` confirm that the SDK supports the exact board and core, read the real pin setup, and catch conflicts.
3. **Project brief and firmware.** `new` and `init` create the project, record the SDK and copy the starting example, so every assumption is written down.
4. **A record of every build.** `build` records which SDK files were compiled and the hashes of the reviewed headers and ELF. `status` shows if anything changed since.

### Skills

| Skill | Responsibility | Typical result |
| --- | --- | --- |
| [fpoc-installer](FPOC/.agents/skills/fpoc-installer/SKILL.md) | Check dependencies and set up the approved tools | A configured toolkit and a list of what is left |
| [nxp-fpoc](FPOC/.agents/skills/nxp-fpoc/SKILL.md) | Start or resume a request and choose the next skill | Project goal, target and next action |
| [fpoc-fit](FPOC/.agents/skills/fpoc-fit/SKILL.md) | Check SDK support, board, package, pin mux, clocks and shared resources | A supported starting example and open hardware questions |
| [fpoc-firmware](FPOC/.agents/skills/fpoc-firmware/SKILL.md) | Adapt drivers, keep initialization intact and build step by step | Editable firmware, ELF and logs |
| [fpoc-debug](FPOC/.agents/skills/fpoc-debug/SKILL.md) | Find the first failure in a build, boot, fault or peripheral | A focused diagnosis and a check that the fix works |

### MCP integrations

FPOC follows Board Migrator's rules for its three MCP servers. None is needed to install, check or build. The `jlink` server is required as soon as the agent touches a board.

| Server | Role | Required? | How it becomes available |
| --- | --- | --- | --- |
| `jlink` | Program, verify, reset and debug the EVK, with your authorization | **Required for flash and debug.** The agent has no other path to the board. | Node.js 18+, SEGGER J-Link and the [J-Link MCP extension](https://marketplace.visualstudio.com/items?itemName=Klievan.jlink-mcp). Vero Coder and Copilot find it automatically. Other agents: `--configure-jlink`. |
| `chipdocs` | Check NXP documentation and hardware facts | Recommended. Local documents are used without it. | Personal sign-in at the shared NXP endpoint in [.mcp.json](FPOC/.mcp.json) or [.codex/config.toml](FPOC/.codex/config.toml) |
| `mcuxpresso-tools` | Find SDKs, toolchains and examples, inspect linker scripts and images | Optional. The CLI covers SDK discovery and builds. | MCUXpresso for VS Code, in an agent that exposes its tools |

See [client setup](FPOC/docs/SETUP.md#board-migrator-mcp-integrations) for details.

### How a build is checked

| Stage | Code | What it verifies |
| --- | --- | --- |
| Discover | [catalog.py](FPOC/fpoc/catalog.py), [environment.py](FPOC/fpoc/environment.py) | Local paths and cached example metadata in `.fpoc/` |
| Specify | [project.py](FPOC/fpoc/project.py) | Typed brief, unique roles, project name and input fingerprint |
| Check the port | [board.py](FPOC/fpoc/board.py), [nxp.py](FPOC/fpoc/nxp.py), [_vendor.py](FPOC/fpoc/_vendor.py) | SDK board, literal pin mux calls, resource conflicts and NXP database checks |
| Attach SDK | [sdk.py](FPOC/fpoc/sdk.py) | West workspace, release and board port, recorded in `sdk.json` |
| Seed | [seeds.py](FPOC/fpoc/seeds.py) | Supported example layout, license marker and a separate application folder |
| Compile | [build.py](FPOC/fpoc/build.py) | Toolchain, board sources actually compiled, and hashes of reviewed headers and ELF |
| Resume | [evidence.py](FPOC/fpoc/evidence.py) | Latest recorded inputs, image identity and optional serial evidence |
| Debug | [debug.py](FPOC/fpoc/debug.py) | Fault decoding, the debug budget, the runtime core clock and the SVD lookup, from verified NXP scripts |
| Quality | [quality.py](FPOC/fpoc/quality.py) | Stubs, project warnings and unbuilt sources block; findings inherited from the seed do not; waivers need approved deviations |

**Keeping the context small.** The CLI caches SDK metadata and keeps full compiler logs on disk. The agent looks up one pad or one function at a time and resumes from the brief and `status`, not from the whole SDK or conversation. This saves tokens. How much depends on the task and the agent.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| Checksum does not match | Download the ZIP and the `.sha256` file again from the release page. |
| The agent does not see the skills | Open the folder that contains `AGENTS.md`, not its parent. Trust the workspace and reload. Repeat Part 1, step 5. |
| No CLI commands | Open the folder with `pyproject.toml`. Check that Python 3.11+ is installed. Run the [smoke test](#smoke-test). |
| SDK not found or wrong version | Run the installer or `setup` again. Check environment variables and the SDK's `MCUX_VERSION` file. |
| Search finds metadata only | Check `local_cmake`. Install the missing SDK example, device and component repositories, then run `index`. |
| Wrong board or core | Check EVK, EVKB or EVKC on the board label. Use the full target returned by `find`. |
| Project already exists | Resume it with `status`. Use a new name for a separate experiment. |
| The agent will not program the EVK | Ask the agent to run `check_setup`. If the jlink tools are missing, install the J-Link MCP extension and reload VS Code. If J-Link is not found, set `jlinkMcp.jlink.installDir`. If no probe is found, check the USB cable and probe type. See [J-Link setup](FPOC/docs/SETUP.md#jlink). |
| Build failed | Open `logs/ROLE.log` (or `output/NAME/build/ROLE.log` for older projects) at the first error. |
| Build is stale | Something changed: the brief, firmware, SDK, `hardware.yaml` or ELF. Review it and rebuild. |
| NXP data missing | Run `nxp`. If verification fails, restore `vendor/` from a clean copy of the same release. |
| Schematic text missing | Install `pdftotext`, check the page numbers and look at scanned drawings yourself. |

More help: [manual installation](FPOC/docs/INSTALL.md), [agent setup](FPOC/docs/CLIENTS.md), [workspace guide](FPOC/docs/WORKSPACES.md) and [validation history](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.13.2/FPOC/docs/VALIDATION.md).

## Maintenance and data handling

Use an approved agent and only approved document folders. An agent may send local tool results to its model. Keep credentials, customer code, board files, probe identities and backups outside the toolkit. The selected NXP scripts and data are included under the NXP terms. SDKs, compilers, Config Tools processor data and customer schematics are provided separately.

**To upgrade,** extract the new ZIP into a fresh folder and repeat Part 1. Back up your projects, then point each project at the new toolkit by updating the engine path in its `.fpoc/workspace.json`. Check one project with `status` and a build before you retire the old toolkit.

**For developers,** tests, fixtures and packaging tools live in the [GitHub source tree](https://github.com/dgex/NXP_FPOC_Tool/tree/main/FPOC). From a Git checkout, run these in `FPOC/` to test changes and rebuild the ZIP:

```sh
uv run --locked --dev pytest -q
uv run --locked --dev ruff check fpoc tests tools
uv run --locked python tools/package.py
```

The builder writes the ZIP and its SHA-256 file to `dist/`. Add new distributable files to [the file list](https://github.com/dgex/NXP_FPOC_Tool/blob/main/FPOC/tools/package-files.txt). SDK-specific tests are skipped when no SDK is available. Keep the NXP notice, agreement, addendum and software inventory with every copy.

Advanced guides on GitHub: [pin, clock and wiring checks](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.13.2/FPOC/docs/ADVANCED.md) · [RT1170 bring-up](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.13.2/FPOC/docs/RT1170.md) · [bench evidence and handoff](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.13.2/FPOC/docs/BENCH.md)

The design draws on [NXP Board Migrator](https://community.nxp.com/t5/Agentic-AI-Development/Getting-Started-with-Board-Migrator-Port-Your-Firmware-to-an-NXP/ta-p/2434886/jump-to/first-unread-message) and the [FRDM-MCXN947 UART routing example](https://github.com/dgex/FPOC_Benchmark/blob/main/docs/UART_PIN_ROUTE.md). This is an independent FAE workbench.
