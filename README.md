# NXP FPOC Tool

Develop MCX and i.MX RT proof-of-concept firmware from a matching MCUXpresso SDK example. The portable FPOC Workbench uses one shared CLI and five skills across coding agents.

> **NXP software notice.** This repository and the workbench release include selected NXP Board Migrator 1.0.0 components in source form. Before downloading, read the [NXP license](codex/vendor/LICENSE.txt), [AI addendum](codex/vendor/LICENSE_ADDENDUM.txt) and [notice](codex/NXP-NOTICE.md). By receiving or using the NXP software you enter into that agreement with NXP. Proceed only for authorized systems and if you accept the terms.

## Get the portable workbench

[Download FPOC-Workbench-0.8.0.zip](https://github.com/dgex/NXP_FPOC_Tool/releases/download/fpoc-v0.8.0/FPOC-Workbench-0.8.0.zip) · [Release and checksum](https://github.com/dgex/NXP_FPOC_Tool/releases/tag/fpoc-v0.8.0) · [Agent setup](codex/docs/CLIENTS.md) · [Architecture and tutorial](codex/README.md)

## Start with three messages

Download the ZIP. Give its local path to your coding agent or extract it and open **FPOC-Workbench/**. Use an approved agent that can read files and run local commands. Send each message separately. You do not need to type terminal commands.

**1. Install the skills**

> Install the FPOC skills from this package for this workspace. Follow START-HERE.md and verify the five skills. Stop before installing dependencies.

**2. Prepare the computer**

> Run fpoc-installer. Check my dependencies, reuse what is installed and install the missing build tools and SDK after I approve the plan. Verify setup.

**3. Start the FPOC**

> Run nxp-fpoc to start my FPOC. Ask me for my board, connected peripherals and what I want to demonstrate. Check pins and clocks, build the firmware and leave the board unprogrammed.

You may need to reload your client, approve a download, accept licenses or complete a sign-in. Python 3.11+ is needed for dependency setup. A missing uv can be installed privately in the workspace. Windows supports automated tool packages through MCUXpresso Installer. Linux and macOS system packages may need manual installation.

[Agent instructions](codex/START-HERE.md) · [Manual setup](codex/docs/INSTALL.md)

GitHub Copilot and Codex can use the shared project skills. Vero Coder receives all five project skills in `.verorules/skills/` automatically. See [Vero setup](codex/docs/CLIENTS.md#vero-coder) for optional global installation. Other clients can use the portable instructions or custom skills export. Claude Code and Gemini CLI have workspace instruction files. The optional MCP integrations depend on the host. SDKs, build tools and Python dependencies are installed separately as needed.

## Source directories

| Directory | Purpose |
| --- | --- |
| [codex/](codex/README.md) | Portable FPOC Workbench. The original directory name is retained for existing checkouts. Open this folder if using Git. |
| [claude/](claude/README.md) | Independent FPOC Forge implementation with its own [architecture](claude/docs/ARCHITECTURE.md) and installer. |

Keep project settings, customer data, credentials, board backups and firmware output private.
