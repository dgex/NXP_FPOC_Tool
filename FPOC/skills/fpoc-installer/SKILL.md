---
name: fpoc-installer
description: Check dependencies, install missing tools and prepare the FPOC workspace using NXP's board-migrator-installer. Use for first installation, a missing SDK, toolchain or MCP setup, J-Link setup for hardware tests, and checking an FAE machine before development.
license: See NXP-NOTICE.md for bundled NXP components
compatibility: Windows, Linux or macOS with Python 3.11+ and the five FPOC skills. Hardware operations require J-Link MCP.
metadata:
  version: "0.15.0"
allowed-tools: Bash(command:*) Read Write Glob Grep AskUserQuestion mcp__chipdocs__* mcp__mcuxpresso-tools__* mcp__jlink__check_setup
---

# FPOC installer

The installed toolkit root is `nxp-fpoc/scripts/` in the user skills directory. Resolve it from the loaded skill. For a source checkout use the repository root. For existing projects retain the engine in `.fpoc/workspace.json`.

Run dependency setup only, from the toolkit root: the folder that contains `install.py`, `run.py` and `AGENTS.md`. Resolve its absolute path and run every shell command there yourself on behalf of the FAE. Use absolute paths. Do not use `~` or `$HOME`. Assume Windows with cmd.exe unless the shell shows otherwise.

A request to install the skills alone belongs to stage 1 of `START-HERE.md` under the toolkit root, which needs no Python. Do not use this skill for it.

## Steps

1. Review `NXP-NOTICE.md`. Find Python 3.11 or newer by running `python --version`, then `py -3 --version` (Windows launcher), then `python3 --version`. Use the first interpreter that works in every later command; the commands below are written with `python`. If none is found, explain the approved Python installation step and resume after it is available. Do not install Python or accept licenses for the FAE.
2. Run `python -B install.py --auto --agent PROFILE` without `--apply`. Use `vero`, `copilot`, `codex`, `claude`, `gemini` or `generic` according to the host. Read the original NXP installer rules with `python -B install.py --guide rules`, and only the relevant sections with `--guide 2.1` through `--guide 2.8`. Follow `docs/INSTALL.md` under the toolkit root.
3. Reuse the detected SDK, west environment and compiler. If an existing SDK is elsewhere, add `--sdk PATH`. Auto mode proposes the SDK subset when it is missing (about 2 GiB), a private uv if missing, and missing Windows build tools. On Linux and macOS, system packages are reported only. Keep build requirements separate from flash and debug requirements.
4. Ask whether the FAE plans hardware tests. As in Board Migrator, flashing and runtime debug require the `jlink` MCP server. For automatic selection, follow docs/SETUP.md#automatic-probe-selection. Preview `python -B install.py --agent PROFILE --agent-only --auto-probe` after dependency setup. Obtain approval before --apply. Skip stock Vero registration with --no-configure-jlink when planning automatic selection. MCU-Link CMSIS-DAP with the native backend needs LinkServer and Arm objcopy, plus Arm GDB for snapshots. For stock J-Link tests, follow the `jlink` section of `docs/SETUP.md`: check Node.js 18+, SEGGER J-Link software and the Klievan.jlink-mcp VS Code extension, and add the missing ones to the plan.
   - Vero Coder 2.3.8 on Windows reads its own mcpServers in %APPDATA%\Code\User\globalStorage\ace-dma.vero-dev\settings\vero_mcp_settings.json. The Windows dependency plan automatically includes jlink when available. Show the proposed entry before approval. Use --no-configure-jlink to skip registration. For a separate repair, preview with python -B install.py --agent vero --agent-only --configure-jlink. Show the file and entry, including JLINK_INSTALL_DIR. After approval repeat with --apply. Report the adjacent backup and reload VS Code. Never add autoApprove or replace a conflicting entry.
   - GitHub Copilot uses native VS Code registration. Omit --configure-jlink. For versioned SEGGER folders, offer to back up settings.json and set only jlinkMcp.jlink.installDir after approval.
   - For Codex use --agent codex --configure-jlink.
   - Config Tools and `mcuxpresso-tools` stay optional. Check client MCP availability only where authorized. Never contact hardware during setup.
5. Request explicit approval for each proposed install. Show one concise plan with downloads, locations and required manual actions. Wait for approval. Then run the same selection with `--apply`. Install optional Windows components only when requested, using `--windows-tools` with the selected names, including `build` when needed. If a reload is required, explain it and recheck after the restart. Do not retry failed system installs without approval.
6. Verify with `python run.py doctor` and `python run.py nxp`. Confirm the SDK, west, Git, CMake, Ninja and the Arm compiler, and report any unresolved items. After a VS Code reload, report whether the client lists the `jlink` tools and what its `check_setup` tool reports, or that `jlink` is missing and required before any hardware test.

## Stop

Do not set a target device, flash, create a project or access a probe in this stage. When setup is ready, stop and offer the prompt "Run nxp-fpoc to start my FPOC."