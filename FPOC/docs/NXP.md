# NXP pin and clock integration

Start from an exact SDK board and core. The SDK supplies the reference application and its initialization code. The device database tells you which functions a package pin can support. The PCB schematic, netlist, assembly options and actual board determine what is connected. Keep these sources separate.

## Register the local tools

Selected Board Migrator 1.0.0 components are included under the [NXP license and AI addendum](../NXP-NOTICE.md). The workbench verifies the bundled source and loads the requested utilities automatically. Install [MCUXpresso Config Tools](https://www.nxp.com/design/design-center/software/development-software/mcuxpresso-software-and-tools-/mcuxpresso-config-tools-pins-clocks-and-peripherals%3AMCUXpresso-Config-Tools) separately for fresh exports. For SDK setup see [the installer guide](INSTALL.md).

```sh
uv run --locked fpoc nxp
uv run --locked fpoc nxp --tools /path/to/MCUX_CFG_26.12
uv run --locked fpoc doctor
```

The Config Tools path is the directory containing bin/tools or bin/tools.exe. If the NXP locator finds it automatically, omit the second command. Settings stay in ignored .fpoc/nxp.json. MCUX_CONFIG_TOOLS_PATH overrides the saved Config Tools location. MCUX_CONFIG_MCU_DATA_DIR can point to an existing device data folder. Config Tools may download device data on first use.

### Working offline

The local check, pin, trace and documents commands do not launch Config Tools or contact ChipDocs. For explicit plans, check reports config_tools_cache when the executable is installed. Inspect pin_model_found and board_folder_found before generating. The Board Migrator JSON tables support static checks even if both are false. Generating fresh C files requires the vendor's processor data.

For a disconnected machine, select **Edit > Preferences > Work offline** in Config Tools. In **Data Manager** import the matching release's exported processor and board data ZIP. For the two examples use MCXN947 with FRDM-MCXN947, and MIMXRT1176 with MIMXRT1170-EVKB. See section 9.9 of the installed 26.12 user guide. The Linux adapter looks under `~/.nxp/mcu_data_26.12` for this release. Set `MCUX_CONFIG_MCU_DATA_DIR` if the vendor scripts need a different directory containing processors/. This variable directs the scripts to existing data. Import the same data into Config Tools itself.

The workbench pins the SHA-256 digest of vendor/files.json. Each requested file is checked before use. The adapter stages only verified files in a temporary directory and runs the utilities with the current user’s privileges. Run `uv run --locked fpoc nxp` to verify the entire set.

## Identify the package and route

```sh
uv run --locked fpoc pin FRDM-MCXN947 P1_8
uv run --locked fpoc check examples/mcx-checked.json --sdk "PATH"
uv run --locked fpoc check examples/rt1170-checked.json --sdk "PATH"
```

The adapter uses NXP's pin-clock-config database, pin_data, pin_check, clock_check and config_tools. For an explicit nxp plan the checker validates the board's default part. Alternate part selections require independent review. MCXN947VDF is the SDK package identifier associated here with orderable MCXN947VDFT. No arbitrary suffix matching is used.

For each required pad, declare both seed_pins (C mux call) and nxp.routes (exact database peripheral and signal). Use the same pad spelling. The checks compare the package ball and signal with Config Tools annotations in pin_mux.c. They cannot establish runtime signal direction, preprocessor choices or external wiring. Additional SDK declarations may be conditional. Inspect them before enabling hardware.

For a clock target specify the configuration function, output ID and expected integer Hz. Default tolerance is zero. The vendor checker reads the boot selection and the output frequencies recorded in clock_config.c. It does not recalculate PLL registers or measure the crystal. For MCXN947 core 0 only, flexcomm_console_hz also checks the literal FRO12M selection, Flexcomm divider, console frequency and app.h instance against the reference port. For RT1170 choose the relevant core root explicitly.

Checked plans compare the package and processor metadata across the selected pin and clock exports and reject conflicting board names. Build validation checks that the selected SDK clock_config.c, hardware_init.c and asserted pin_mux.c appear in CMake's compilation database. New build records also track the reviewed board.h, app.h and clock_config.h files when available so a later edit invalidates the stored build.

## Trace the physical board

```sh
uv run --locked fpoc documents FRDM-MCXN947 C --pdf /path/to/90818-MCXN947SH.pdf
uv run --locked fpoc trace FRDM-MCXN947 C P1_16
uv run --locked fpoc trace FRDM-MCXN947 C R55
```

Use the actual board name and schematic revision. Each documents invocation replaces that revision's index. Add --netlist and --bom in the same command when available. Inputs remain local. Re-index after file changes. For short PDF excerpts configure FPOC_DOCS to the approved document directory and run `uv run --locked fpoc cite docs 90818-MCXN947SH.pdf R55 --page 7`.

The original Board Migrator inputs_tables and inputs_index utilities parse the files. A schematic page match is a pointer to inspect. The [MCXN947 example](https://github.com/dgex/FPOC_Benchmark/blob/main/docs/UART_PIN_ROUTE.md) demonstrates why to check U6, R55 and R56 on sheet 7. Do not infer a connection or population state from PDF text proximity.

Netlist CSV columns are net,refdes,pin. BOM CSV can use refdes,value,populated. In a checked brief set target revision to the index key, nxp.mcu_ref to the MCU reference and a route's endpoint to a direct REFDES.PIN node. The checker maps pad to package ball, requires a single shared net, flags additional nodes and rejects endpoints marked unpopulated. No automatic inference crosses a resistor, switch, bridge or unpopulated link. Review such networks manually. Missing BOM evidence remains an open item.

## Generate into a separate directory

```sh
uv run --locked fpoc init examples/mcx-checked.json --sdk "PATH"
uv run --locked fpoc build mcx-checked
uv run --locked fpoc generate mcx-checked main
```

Skip init for an existing project. The generator uses NXP's gen_config.py and a temporary pin list and clock manifest. The example asserts the reference routes. Targets check the generated clock plan. They do not synthesize arbitrary PLL settings. A failure leaves the SDK and application untouched. Candidate files under output/NAME/generated/ROLE are never compiled automatically. Verify the selected core, package, board, initialization calls, pin directions, timing, electrical levels and all additional pins before integrating any changes. A partial request may omit essential application-specific pins. Review a previous candidate before moving it and regenerating.

## ChipDocs

The optional chipdocs entry in .codex/config.toml and .mcp.json uses the [official NXP OAuth service](https://community.nxp.com/t5/Agentic-AI-Development/Getting-Started-MCP-Server-for-Documentation/ta-p/2415278/jump-to/first-unread-message). Use your client’s authentication flow. For Codex, in a trusted workbench terminal run `codex mcp login chipdocs`, sign in to your authorized account, check `codex mcp list` and reload the client. Each user authenticates individually. Never save tokens in this repository.

Have the agent discover read-only ChipDocs tools and request the specific pad mux, clock source or device limit for the exact public part. Record the returned document name, revision, page and unresolved conflicts in local project notes. Do not send customer documents, code, board drawings or project identifiers. ChipDocs is queried by the agent. Local checks make no ChipDocs requests. Without access the integration must report that source as unverified.
