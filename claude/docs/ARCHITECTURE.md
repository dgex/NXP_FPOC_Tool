# FPOC Forge - architecture

## 1. Principles

1. **Scripts decide, the model reasons.** Anything deterministic (pin legality, conflicts, path
   rewriting, log parsing, fault bit decoding, leak scanning, gates) is Python with stable finding
   codes. The model plans, writes application code and talks to the FAE.
2. **Facts carry sources.** Pin DB, SDK board files, schematic-cited overrides, FAE documents,
   chipdocs. The tool ships no hand-typed hardware tables.
3. **Artifacts are the contract.** Every stage reads/writes files in the workspace; a new session
   resumes from `fpoc status` alone.
4. **Gate once, then flow.** One hard gate (hardware plan) bound to file hashes; the rest runs with
   documented defaults and budgets.
5. **Small context.** Per-stage instruction files, indexed SDK, digested logs, KEY=VALUE output.

## 2. Workspace layout

```
<workspace>/
  brief.json              customer ask, board, SDK, features, acceptance (+ console regexes), scrub terms
  hw_plan.json            one entry per signal + waivers  (HW gate input)
  board_overrides.json    schematic facts: headers, IO voltage, on-board devices, extra reserved pins
  fpoc/
    state.json            stage, decisions, assumptions, gate hashes, config, events (last 200)
    sdk_index.json        boards, examples (name/path/drivers/summary/pin_mux), drivers, devices, proven muxes
    board_profile.json    SDK board.h defines, pin groups, reserved pins (+ overrides)
    hw_report.md          last hw check (signals table + findings)
    pin_info.json         Board Migrator generator input (optional)
    provenance.json       base example, SDK version, scaffold mode
    logs/                 build_NNN.log, flash_*.log, serial_*.log
  project/<name>/         the POC firmware (copy or freestanding import)
  deliver/<name>_fpoc_vN/ + .zip
```

## 3. Modules (`skills/fpoc/scripts/fpoclib`)

| Module | Commands | Notes |
|---|---|---|
| state | init status decide find assume approve gate stage config | HW gate = sha256 of hw_plan.json + board_profile.json |
| env | env | tool discovery: PATH, brief.tools, ~/.mcuxpressotools, NXP/SEGGER default dirs |
| sdk_index | sdk index/find/show/drivers/proven | classic 2.x and west-based layouts; Config Tools YAML parsed for proven muxes |
| pinmux_parse | (library) | Config Tools YAML (wrapped lines), IOMUXC_SetPinMux, PORT_SetPinConfig + port_pin_config_t |
| pindb | (library) | loaders: FPOC_PINDB_DIR / Board Migrator / fsl_iomuxc.h / SDK-proven (partial); strict signal match; special roles |
| board_profile | board extract | debug console via BOARD_DEBUG_UART_INSTANCE, group-name categories, overrides merge |
| hw_guard | hw check/pininfo/verify-pinmux | 30+ finding codes, waivers, wiring table for the README |
| scaffold | scaffold | classic: copy + rewrite `${ProjDirPath}/../..` and `../../..` paths to absolute SDK paths |
| build | build digest | unique diagnostics, linker errors, CMake errors, memory table, hints |
| lint | lint | L01-L08 bring-up rules, macro resolution for handler/instance names |
| bringup | flash serial fault | LinkServer/J-Link/pyOCD; pyserial expect; CFSR/HFSR/SFSR decode + addr2line |
| deliver | deliver | SDK path -> SdkRootDirPath, README template, D01-D06 checks, zip |

## 4. HW check pipeline

```
hw_plan.signal ─► pin DB lookup (name / alias P1_8=PIO1_8 / ball) ─► supply? ─► peripheral on pin? ─► signal match (strict)
               ─► special roles of the pin (SWD, BOOT_MODE/CFG, ISP, XTAL, FlexSPI-A) ─► board reserved (SDK profile + overrides, direction-aware)
               ─► SDK-proven route? ─► header map ─► electrical (level, pull-up, transceiver, ADC range, current) ─► FLEXCOMM mode set
               ─► waivers (code [+pin] + reason) ─► report + gate event (with hashes)
```

## 5. What came from Board Migrator, what changed

Kept: read-only SDK, new project outside the SDK, hardware facts only from artifacts, artifact
gates, SDK structure index, Config Tools YAML as pin truth, KEY=VALUE script output, debug budget,
fault decode delegated to a specialised step, packaging with a notice.

Changed for POC speed: one gate instead of four stops; light state file instead of a hash-chained
journal; feature list + acceptance regexes instead of a full feature-fidelity inventory; recipes
for greenfield work instead of source layer labelling; deterministic electrical/board-reserved
checks added (Board Migrator relies on the model + chipdocs for those); build digest and lint
added to cut debug iterations.

## 6. Extending

- New check: add a finding in `hw_guard.check` or a rule in `lint.run` with a stable code, add a
  test case in `tests/test_fpoc.py`.
- New board facts for the team: share `board_overrides.json` files per board (schematic-cited) in a
  team repo; copy into the workspace at intake.
- New recipe: `skills/fpoc/recipes/<name>.md`, add it to the recipes README table.
