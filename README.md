# NXP FPOC Tool

Develop MCX and i.MX RT proof-of-concept firmware from a matching MCUXpresso SDK example. The portable FPOC Workbench uses one shared CLI and five skills across coding agents.

> **NXP software notice.** This repository and the workbench release include selected NXP Board Migrator 1.0.0 components in source form. Before downloading, read the [NXP license](FPOC/vendor/LICENSE.txt), [AI addendum](FPOC/vendor/LICENSE_ADDENDUM.txt) and [notice](FPOC/NXP-NOTICE.md). By receiving or using the NXP software you enter into that agreement with NXP. Proceed only for authorized systems and if you accept the terms.

## Get the portable workbench

[Download FPOC-Workbench-0.10.2.zip](https://github.com/dgex/NXP_FPOC_Tool/releases/download/fpoc-v0.10.2/FPOC-Workbench-0.10.2.zip) · [Release and checksum](https://github.com/dgex/NXP_FPOC_Tool/releases/tag/fpoc-v0.10.2) · [Agent setup](FPOC/docs/CLIENTS.md) · [Architecture and tutorial](FPOC/README.md)

The ZIP contains the firmware workflow and setup guides. See the [advanced walkthroughs](FPOC/docs/ADVANCED.md) and [bench guide](FPOC/docs/BENCH.md) on GitHub. Developer tests and packaging tools are in the [FPOC source tree](FPOC/).

## First-time setup and project layout

Follow the guide to extract the ZIP, set up the skills and create a project through chat. [First-time guide](FPOC/START-HERE.md)

See how shared SDKs, tools and reference documents fit alongside the individual project workspaces. [Folder layout](FPOC/README.md#folder-layout-for-multiple-projects)

## Start with three messages

Download the ZIP. Give its local path to your coding agent or extract it and open **FPOC-Workbench/**. Use an approved agent that can read files and run local commands. Send each message separately. You do not need to type terminal commands.

**1. Install the skills**

> Install the FPOC skills from this package for this workspace. Follow START-HERE.md and verify the five skills. Stop before installing dependencies.

**2. Prepare the computer**

> Run fpoc-installer. Check my dependencies, reuse what is installed and install the missing build tools and SDK after I approve the plan. Verify setup.

**3. Start the FPOC**

> $nxp-fpoc Create a new project called RT1170-Display.

In the 0.11.0 source tree, the skill creates the workspace and returns a folder link. Ask it to review your documents and start firmware when ready. [Single-project guide](FPOC/docs/WORKSPACES.md)

You may need to reload your client, approve a download, accept licenses or complete a sign-in. Python 3.11+ is needed for dependency setup. A missing uv can be installed privately in the workspace. Windows supports automated tool packages through MCUXpresso Installer. Linux and macOS system packages may need manual installation.

[Agent instructions](FPOC/START-HERE.md) · [Manual setup](FPOC/docs/INSTALL.md)

GitHub Copilot and Codex can use the shared project skills. Vero Coder receives all five project skills in `.verorules/skills/` automatically. See [Vero setup](FPOC/docs/CLIENTS.md#vero-coder) for optional global installation. Other clients can use the portable instructions or custom skills export. Claude Code and Gemini CLI have workspace instruction files. The optional MCP integrations depend on the host. SDKs, build tools and Python dependencies are installed separately as needed.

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

## Source directories

| Directory | Purpose |
| --- | --- |
| [FPOC/](FPOC/README.md) | Portable FPOC Workbench. Open this folder if using Git. |

Keep project settings, customer data, credentials, board backups and firmware output private.
