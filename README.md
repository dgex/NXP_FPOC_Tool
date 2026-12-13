# NXP FPOC Tool

Develop MCX and i.MX RT proof-of-concept firmware from a matching MCUXpresso SDK example. The portable FPOC Workbench uses one shared CLI and five skills across coding agents.

> **NXP software notice.** This repository and the workbench release include selected NXP Board Migrator 1.0.0 components in source form. Before downloading, read the [NXP license](codex/vendor/LICENSE.txt), [AI addendum](codex/vendor/LICENSE_ADDENDUM.txt) and [notice](codex/NXP-NOTICE.md). By receiving or using the NXP software you enter into that agreement with NXP. Proceed only for authorized systems and if you accept the terms.

## Get the portable workbench

[Download FPOC-Workbench-0.7.0.zip](https://github.com/dgex/NXP_FPOC_Tool/releases/download/fpoc-v0.7.0/FPOC-Workbench-0.7.0.zip) · [Release and checksum](https://github.com/dgex/NXP_FPOC_Tool/releases/tag/fpoc-v0.7.0) · [Agent setup](codex/docs/CLIENTS.md) · [Architecture and tutorial](codex/README.md)

1. Extract the ZIP and open **FPOC-Workbench/** in the approved client. Selected NXP tools and data are included as individual files. Start with the [step-by-step installation guide](codex/docs/INSTALL.md).
2. With Python 3.11+ and uv installed, preview setup with `python -B install.py`. See the [installer guide](codex/docs/INSTALL.md) to reuse an SDK or download the MCX and RT SDK subset.
3. Ask your agent to read AGENTS.md and use fpoc-installer. For the first firmware example follow the [UART tutorial](codex/README.md#build-your-first-firmware).

GitHub Copilot and Codex can use the shared project skills. Vero Coder receives all five project skills in `.verorules/skills/` automatically. See [Vero setup](codex/docs/CLIENTS.md#vero-coder) for optional global installation. Other clients can use the portable instructions or custom skills export. Claude Code and Gemini CLI have workspace instruction files. The optional MCP integrations depend on the host. SDKs, build tools and Python dependencies are installed separately as needed.

## Source directories

| Directory | Purpose |
| --- | --- |
| [codex/](codex/README.md) | Portable FPOC Workbench. The original directory name is retained for existing checkouts. Open this folder if using Git. |
| [claude/](claude/README.md) | Independent FPOC Forge implementation with its own [architecture](claude/docs/ARCHITECTURE.md) and installer. |

Keep project settings, customer data, credentials, board backups and firmware output private.
