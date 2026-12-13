---
name: fpoc-bringup
description: Build, flash and on-board verification loop for FPOC Forge on NXP MCX / i.MX RT boards - compact build digests, static bring-up lint, flashing via LinkServer / J-Link / pyOCD, console capture against acceptance regexes, and Cortex-M fault decoding with a fixed debug budget. Use for stages 3-4 of an FPOC, or when an FAE's POC firmware does not build, does not print, or hard-faults.
license: Proprietary - internal FAE tool
metadata:
  version: "0.1.0"
allowed-tools: Bash Read Write Edit Grep AskUserQuestion
---

# FPOC bring-up

`S` = `python <fpoc skill>/scripts/fpoc.py` (sibling `../fpoc/scripts/fpoc.py`), from the workspace root.

## Build loop (stage 3) - max 6 iterations, then STOP and report

1. `S build` -> `BUILD=`, `E`/`W` lines (unique, file:line), `MEM`, `HINT`, `ELF=`, `LOG=`.
   Never print the log; open it only around the first error (`grep -n -m3 error <LOG>`).
2. Fix the first error first. Typical: missing driver component (add the SDK driver to the build
   the way the example adds its drivers: CMake `mcux_add_source`/component list, or Kconfig
   `CONFIG_MCUX_COMPONENT_driver.<ip>=y` on west-based SDKs), API changed in this SDK version
   (grep the header), duplicate symbol.
3. `S lint` on pass: ERROR must be fixed (L01 handler name not in the vector table = ISR never
   runs). WARN: fix or record why it is fine (`S assume`).

## Bench loop (stage 4) - max 5 iterations or 30 min, then STOP and report

Pre-condition: `S find --topic hardware_connected` is yes (else ask once, see stage_4.md).

1. `S flash` (device from `S flash --list --filter <part>`, stored as `flash_device`).
   `--dry-run` shows the exact command.
2. `S serial --expect "<acceptance regex>" --timeout 10` per acceptance item; `--send "cmd\r"` for
   interactive demos.
3. When it fails, triage bottom-up and stop at the first broken tier:

| Symptom | Check (cheapest first) |
|---|---|
| Flash fails | probe held by another debugger/IDE; wrong `flash_device`; board power/USB; target in low power -> ISP/boot pin recovery per board guide |
| No console output | serial port/baud vs `BOARD_DEBUG_UART_BAUDRATE`; console instance vs pins (`S hw verify-pinmux`); MCX input buffer on RX; clocks for the console instance; hard fault before the first print |
| Garbage on console | baud / clock source frequency mismatch (`clock_config.c` vs the debug console init), wrong crystal assumption |
| Prints then stops | hard fault or blocking wait without timeout; read fault registers |
| Peripheral silent (I2C NAK, SPI zeros) | wiring per the approved table; pull-ups; device address/mode; peripheral clock + reset; pin function (`S hw verify-pinmux`); scope/logic analyzer request to the FAE |
| Hard fault | read CFSR/HFSR/BFAR/MMFAR (+SFSR on Armv8-M) and stacked PC/LR, then `S fault --cfsr 0x.. --hfsr 0x.. --bfar 0x.. --pc 0x.. --lr 0x..` |

Reading fault registers: with a debugger session (MCUXpresso for VS Code, LinkServer gdbserver,
J-Link GDB server, or Board Migrator's jlink MCP via `mcu-runtime-debug`) halt and read memory
0xE000ED28 (CFSR), 0xE000ED2C (HFSR), 0xE000ED34 (MMFAR), 0xE000ED38 (BFAR); Armv8-M secure
fault: 0xE000EDE4 (SFSR), 0xE000EDE8 (SFAR). Those are Arm architectural addresses (SCB).

4. `S fault` prints the decoded bits and `LIKELY` causes; a PRECISERR/IMPRECISERR with BFAR in
   peripheral space is almost always a peripheral used before its clock/reset was set up.
5. Each iteration: one hypothesis, one change, rebuild, re-flash, re-check. Record the result in
   one line (`S assume --text "bench: <hypothesis> -> <result>"`).

On budget exhaustion: report to the FAE - symptom, what was ruled out, best hypothesis, the one
measurement that would decide it (e.g. "scope SCL at J2-20").
