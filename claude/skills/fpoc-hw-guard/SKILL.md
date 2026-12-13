---
name: fpoc-hw-guard
description: Hardware guard for FPOC Forge - turns a POC brief into a pin/signal plan (hw_plan.json) for an NXP MCX or i.MX RT board and checks it deterministically against the pin database, the board's own pin usage and electrical rules before any code exists. Use for stage 1 of an FPOC, or whenever an FAE asks "can I put X on pin Y" / "check my wiring" for an NXP board.
license: Proprietary - internal FAE tool
metadata:
  version: "0.1.0"
allowed-tools: Bash Read Write Edit Grep AskUserQuestion
---

# FPOC HW guard

`S` = `python <fpoc skill>/scripts/fpoc.py` (sibling folder `../fpoc/scripts/fpoc.py`), run from the
workspace root. The script does the checking; you build the plan from sources and fix findings.

## Sources, in order of authority (never memory)

1. Pin legality: the pin database `S hw check` loads (Board Migrator device data, the SDK's
   `fsl_iomuxc.h` for i.MX RT, or - partial - the SDK examples). The report names the source.
2. What the board already uses: `fpoc/board_profile.json` from `S board extract` (SDK board files).
3. What the board routes where: `board_overrides.json` filled from the board schematic / user
   guide, each entry with `source` (doc + page). This is the only hand-entered hardware data.
4. External parts: their datasheets (voltage, pull-ups, I2C address, SPI mode, timing) - cite pages.
5. chipdocs MCP (if present) for NXP facts missing from 1-3.

## hw_plan.json format

```json
{"board": "FRDM-MCXN947", "soc": "MCXN947VDFT", "io_voltage_v": 3.3,
 "signals": [
  {"id": "i2c_sda", "function": "I2C SDA to BME280", "pin": "P4_0", "peripheral": "LP_FLEXCOMM2",
   "signal": "LPFLEXCOMM_P0", "direction": "bidir", "mode": "i2c", "ext_device": "BME280 (ds p.32)",
   "ext_voltage_v": 3.3, "pullup": "4.7k on module R3", "header": "J2-18", "verified": true}
 ],
 "waivers": [{"code": "RESERVED_LED", "pin": "P0_10", "reason": "LED kept: the active-low INT line tolerates the LED load (checked, schematic p.4)"}]}
```

- `pin` / `peripheral` / `signal`: spell them as the pin database does (`S hw check` errors list
  the legal pins for a peripheral/signal, and `S sdk proven <ip>` shows SDK-used routes).
- `direction`: in | out | bidir | analog. Inputs (`in`, `bidir`) get the input-buffer check later.
- `mode`: uart | spi | i2c (needed for FLEXCOMM instances), `loopback` for CAN without transceiver.
- Electrical keys the checker reads: `ext_voltage_v`, `level_shifter`, `pullup`, `transceiver`,
  `max_input_v` (analog), `current_ma` (loads), `header`.
- `use: "board_default"` for pins you keep as the board has them (console, LEDs).

## Procedure

1. `S board extract`; fill `board_overrides.json` (`headers`, `io_voltage_v`, `vref_v`,
   `onboard_devices`, extra `reserved`) from the schematic for what the POC touches; re-extract.
2. Draft the plan: recipe in `../fpoc/recipes/`, prefer SDK-proven routes on the board's headers,
   avoid pins the profile reserves. Read `references/electrical_checklist.md` and the family section
   of `references/family_pitfalls.md` once.
3. `S hw check` -> fix ERRORs (max 3 rounds), review WARNs. Typical fixes are in the finding text
   (it lists alternative legal pins).
4. Present the HW gate (see `../fpoc/references/stage_1.md`), then `S approve hw --answer ...`.
5. After pin_mux.c exists: `S hw verify-pinmux --pin-mux <file>`. To generate pin_mux.c with
   Board Migrator's Config Tools generator: `S hw pininfo` writes `fpoc/pin_info.json` in its format.

## Finding codes (most common)

ERROR: PIN_UNKNOWN, SIGNAL_NOT_ON_PIN, SIGNAL_MISMATCH, PIN_IS_SUPPLY, DUPLICATE_PIN,
RESERVED_DEBUG (SWD pins), RESERVED_BOOT_STRAP (BOOT_MODE), RESERVED_DEBUG_CONSOLE, LEVEL_MISMATCH,
CAN_NO_TRANSCEIVER, ADC_OVERVOLTAGE, PIN_OVERCURRENT, FLEXCOMM_MODE_CONFLICT, HEADER_MISMATCH,
PINDB_UNAVAILABLE, INPUT_BUFFER_DISABLED / PIN_NOT_CONFIGURED / WRONG_FUNCTION (verify-pinmux).
WARN: HEADER_MAP_MISSING, NOT_ON_HEADER, RESERVED_LED/BUTTON/BOARD_FUNCTION, RESERVED_CRYSTAL,
RESERVED_BOOT_FLASH, boot-config straps, DEBUG_AUX_PIN (SWO/TDO), I2C_PULLUP_UNSPECIFIED,
I2C_INTERNAL_PULLUP, IO_VOLTAGE_UNKNOWN, ADC_RANGE_UNSPECIFIED, PIN_CURRENT_CHECK, DUPLICATE_SIGNAL,
FLEXCOMM_UART_I2C, PINDB_PARTIAL / PIN_UNVERIFIED.
