---
name: fpoc-debug
description: Diagnose MCX and i.MX RT build failures, boot stalls, Cortex-M exceptions and peripheral bring-up with bounded inspection.
---

Use the current build/ROLE.elf, matching SDK and exact probe. The `jlink` MCP server is required for every target operation: connect, flash, reset, halt, memory and register reads and fault capture. There is no command-line fallback. Never run JLinkExe, LinkServer, pyOCD, OpenOCD or IDE scripts yourself. Start with its `check_setup` tool. For an MCU-Link, CMSIS-DAP or ST-Link probe, use the same server with its OpenOCD backend (PROBE_TYPE=openocd), which is beta and has no RTT. If the client does not expose `jlink` or `check_setup` reports a blocker, stop target work, report it and offer [fpoc-installer](../fpoc-installer/SKILL.md) to complete the [J-Link setup](../../../docs/SETUP.md#jlink). Until then, limit work to build failures and offline analysis of existing logs, ELF files and recorded fault data, and report the runtime check as not done. Check board, voltage, straps, core and reset mode before modifying software. Connect, flash or reset only within the user's hardware authorization. Flash writes replace the application. Match the probe serial and verify readback.

- Build failure — inspect the first compiler or linker error, one include chain and the relevant Kconfig or CMake entry. Avoid dumping entire logs.
- Boot stall — distinguish ROM, reset handler, board initialization and main by PC and the ELF. Check vector table, boot source, linker placement and external memory. On RT1170 B, a system reset under debug can leave PC at 0x00223104. See the [physical reset sequence](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.12.0/FPOC/docs/RT1170.md).
- Fault — capture stacked PC/LR, active stack and available fault status registers before reset. Use arm-none-eabi-addr2line with the matching ELF. Check fault address validity bits. Match register availability to the core.
- Peripheral — trace clock gate and divider, actual mux and input selection, external net, then IRQ/DMA path. Check console conflicts. Verify one observable signal before enabling the next layer.

Record the failure signature, one change and outcome. If a signature repeats, gather new evidence before retrying. Avoid repeated flashing for an unchanged symptom.
