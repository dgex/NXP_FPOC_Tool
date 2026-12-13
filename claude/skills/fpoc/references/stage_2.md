# Stage 2 - scaffold + pins

1. `S gate --stage 2` must pass (HW gate approved and not stale).
2. Choose the base example: `S sdk find "<main peripheral> <feature words>"`. Prefer the example
   that already uses the most of the needed drivers; for multi-peripheral POCs start from the one
   with the hardest peripheral (DMA, display, CAN, ML) and add the simple ones.
3. Create the project:
   - MCUXpresso for VS Code MCP available: import the example as a FREESTANDING project into
     `./project/<name>/`, then `S config --set project_dir=<path>` and record the example with
     `S decide --topic base_example --answer <name>`.
   - Otherwise `S scaffold --example <name> --name <poc_name>` (copies, rewrites SDK paths, sets
     `project_dir`; west-based SDKs get an assisted copy - say so to the FAE).
4. Pins - pick ONE route and note it with `S decide --topic pinmux_route`:
   a. Board Migrator installed: `S hw pininfo` -> run its `pin-clock-config` generator with
      `fpoc/pin_info.json` into the project's board folder.
   b. Config Tools GUI by the FAE (open the project's .mex, apply the plan, regenerate).
   c. Merge from SDK: copy the pin functions of the SDK examples that `S sdk proven` listed into the
      project's `pin_mux.c/h` (real SDK code, keep their YAML block), call them from `BOARD_InitHardware`.
   Then `S hw verify-pinmux --pin-mux <project>/pin_mux.c` must pass (wrong function, missing pin,
   input buffer disabled on an input -> fix and re-run).
5. Clocks: keep the example's `clock_config.c` unless the brief needs another core/peripheral
   clock; peripheral clock attach/divider/reset go next to the init code, copied from that
   peripheral's SDK example (`S lint` L03/L04 check it).
6. Replace the demo behaviour with the POC features (`brief.features`, `must` first). Keep structure,
   file names and SDK style; remove the example's demo prints and magic numbers.
7. `S stage --set 3`.
