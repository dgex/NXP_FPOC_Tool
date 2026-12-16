---
name: fpoc-debug
description: Diagnose MCX and i.MX RT build failures, boot stalls, Cortex-M exceptions and peripheral bring-up with bounded inspection. Use when a build fails, the board does not boot, firmware hard faults or hangs, a peripheral does not respond, or for board bring-up, flashing and runtime debug through the jlink MCP server.
license: See NXP-NOTICE.md for bundled NXP components
compatibility: Windows, Linux or macOS with Python 3.11+ and the five FPOC skills. Hardware operations require J-Link MCP.
metadata:
  version: "0.15.0"
allowed-tools: Bash(command:*) Read Write Glob Grep AskUserQuestion mcp__jlink__*
---

# FPOC debug

The installed toolkit root is `nxp-fpoc/scripts/` in the user skills directory. Resolve it from the loaded skill. For a source checkout use the repository root. For existing projects retain the engine in `.fpoc/workspace.json`.

Run shell commands yourself from the toolkit root or project workspace: the folder that contains `run.py`. Use absolute paths. Do not use `~` or `$HOME`. If `python` is not found, use `py -3` (Windows) or `python3`. The subcommands below follow `python run.py`. For legacy `output/NAME` projects, add NAME after the subcommand.

## 1. Target access through jlink

1. Use the current `build/ROLE.elf`, the matching SDK and the exact probe.
2. The `jlink` MCP server is required for every target operation: connect, flash, reset, halt, memory and register reads and fault capture. There is no command-line fallback. Never run JLinkExe, LinkServer, pyOCD, OpenOCD or IDE scripts yourself.
3. After authorization run `python run.py probe` for passive host USB inventory. On ambiguity ask for the exact serial. Never pick the first probe. For absent probes, missing dependencies or a mismatched backend, stay build-only and follow docs/SETUP.md#automatic-probe-selection. Confirm the matching `jlink` server with `check_setup` before target work.
   - With fpoc-linkserver, call `set_device` with absolute project folder, role and serial. Compare the returned MCU:BOARD, core and SHA-256 with the approved build. For each authorized `flash` or `snapshot` supply that serial and sha256. Repeat selection for each operation. Snapshot attaches, halts and may resume on detach. Report readback and any unavailable checks as unverified. Do not assume other tools exist.
   - With Klievan use the exact J-Link device from build/build.json runners or verified brief. For OpenOCD confirm the target config. Confirm the serial again before each access.
4. If the client does not expose `jlink`, or `check_setup` reports a blocker: stop target work, report it and offer the fpoc-installer skill to complete the J-Link setup (the `jlink` section of `docs/SETUP.md` under the toolkit root). Until then, limit work to build failures and offline analysis of existing logs, ELF files and recorded fault data, and report the runtime check as not done.
5. Check board, voltage, straps, core and reset mode before modifying software. Connect, flash or reset only within the user's hardware authorization. Flash writes replace the application. Match the probe serial and verify readback.

## 2. Budget every runtime loop

Use one budget per milestone, for example the role.

1. Run `budget start --milestone ROLE` once.
2. Run `budget flash --milestone ROLE` before each flash.
3. Run `budget check --milestone ROLE` at the start of each round.
4. Run `budget iteration --milestone ROLE --pc PC_OR_SYMBOL --serial-tail "LAST CONSOLE TEXT"` after each failed round.

The defaults are 5 rounds, 15 minutes from the first flash, and a stop after two identical signatures. On a stop, run `budget summary --milestone ROLE`, report the `debug/` summary and wait for the user. Use `budget start --milestone ROLE --force-new` only after the user decides to continue.

## 3. Diagnose by symptom

- **Build failure**: inspect the first compiler or linker error, one include chain and the relevant Kconfig or CMake entry. Avoid dumping entire logs.
- **Boot stall**: distinguish ROM, reset handler, board initialization and `main` by PC and the ELF. Check the vector table, boot source, linker placement and external memory. On RT1170 B, a system reset under debug can leave PC at 0x00223104. See the physical reset sequence: https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.13.2/FPOC/docs/RT1170.md
- **Fault**: capture stacked PC/LR, the active stack and the available fault status registers before reset. Decode them with `fault --cfsr V --hfsr V --bfar V --mmfar V --xpsr V --lr V --stacked R0 R1 R2 R3 R12 LR PC xPSR --elf build/ROLE.elf`, passing only the values read. It checks address validity bits and resolves PC and LR with the matching ELF. Compare the cause with the returned Cortex-M references. Match register availability to the core.
- **Clock**: when the brief marks a clock with `core: true`, run `clock addr`, halt after `BOARD_InitBootClocks` (for example at `main`), read the 4 bytes at `symbol_addr` through `jlink` and run `clock compare --hex "B0 B1 B2 B3"`. A pass shows the firmware set the planned core clock. It does not measure the crystal. A fail belongs to the clock layer.
- **Peripheral**: trace the clock gate and divider, the actual mux and input selection, the external net, then the IRQ/DMA path. Check console conflicts. Verify one observable signal before enabling the next layer. Run `svd` and pass a found path to the `set_svd_path` tool of `jlink` for named registers. Never guess between ambiguous candidates.

## 4. Record and stop

Record the failure signature, one change and its outcome. If a signature repeats, gather new evidence before retrying. Avoid repeated flashing for an unchanged symptom.