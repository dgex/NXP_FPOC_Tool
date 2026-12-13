# Advanced firmware walkthroughs

Run the commands from an installed [FPOC workbench](INSTALL.md).

## Check pins, clocks and wiring

The standard check compares SDK version, board support, package and asserted literal mux settings. For deeper validation, the workbench loads the selected files from vendor/ automatically.

```sh
uv run --locked fpoc nxp
uv run --locked fpoc pin FRDM-MCXN947 P1_8
uv run --locked fpoc check examples/mcx-checked.json --sdk "PATH"
uv run --locked fpoc check examples/rt1170-checked.json --sdk "PATH"
```

The adapter verifies files before use. It includes 375 populated MCX and i.MX RT device tables, 39 board profiles and 33 Config Tools templates. Of those profiles, 36 have a matching default device table. The three MCXW72 profiles reference MCXW727CMFTA, which is missing upstream. The checker flags the gap and cannot confirm those routes. Four empty VNL tables were omitted.

| Evidence | What to verify | What still needs review |
| --- | --- | --- |
| [MCXN947 example](../examples/mcx-checked.json) | P1_8/A1 and P1_9/B1, Flexcomm 4, 150 MHz boot setting and 12 MHz console clock path | UART direction, board revision and physical links |
| [RT1170 example](../examples/rt1170-checked.json) | M7 root at 996 MHz, LPUART1 TX/RX and three panel GPIO routes | Conditional pin groups, panel timing, SDRAM and power |
| SDK C and clock metadata | Literal mux calls, boot function and declared frequencies | Active preprocessor choices, actual crystal and measured clocks |
| CAD netlist and BOM | A direct shared net and any component marked unpopulated | Routes across switches or resistors, voltage and physical assembly |

**Blocked** means a declared requirement conflicts with the available evidence. Correct the target, route or environment before continuing. For example, LPUART4 and LPSPI4 share FC4 on FRDM-MCXN947. **Review** identifies open assumptions. A baseline can compile while hardware questions remain open.

### Trace a board connection

Register approved files under the exact drawing revision. This example uses the FRDM-MCXN947 revision C schematic. Supply your own local PDF.

```sh
uv run --locked fpoc documents FRDM-MCXN947 C --pdf /path/to/90818-MCXN947SH.pdf
uv run --locked fpoc trace FRDM-MCXN947 C P1_16
uv run --locked fpoc trace FRDM-MCXN947 C R55
```

The R55 search should point to sheet 7 of that drawing. Inspect U6 and R55/R56 before using P1_16/P1_17. A PDF result identifies a page to inspect. For connectivity checks include `--netlist` and `--bom` on the same documents command and declare the expected endpoint. A changed source file requires reindexing. See [supported inputs and endpoint checks](NXP.md#trace-the-physical-board).

### Generate and review configuration files

Install [MCUXpresso Config Tools](https://www.nxp.com/design/design-center/software/development-software/mcuxpresso-software-and-tools-/mcuxpresso-config-tools-pins-clocks-and-peripherals%3AMCUXpresso-Config-Tools) separately. Confirm processor and board data in Data Manager before generation. For offline work follow [the cache instructions](NXP.md#working-offline).

```sh
uv run --locked fpoc nxp --tools /path/to/MCUX_CFG_26.12
uv run --locked fpoc init examples/mcx-checked.json --sdk "PATH"
uv run --locked fpoc build mcx-checked
uv run --locked fpoc generate mcx-checked main
```

Inspect the proposed pin_mux.c/.h and clock_config.c/.h under `output/mcx-checked/generated/main/` before integrating them. Compare initialization calls, core, additional pins, electrical settings and clock consumers. The workbench checks requested routes and clock targets against the exports. It leaves the working application and SDK unchanged. Generation does not design arbitrary PLL settings or automatically link candidates.

**Validation boundary.** The installed 26.12 executable was tested offline with no cached processor data. The workbench rejected both incomplete exports. Successful live export still needs verification with those datasets. The generator adapter was also exercised using a fixture. See [validation results](https://github.com/dgex/NXP_FPOC_Tool/blob/fpoc-v0.10.2/FPOC/docs/VALIDATION.md).

### Optional ChipDocs

ChipDocs needs individual NXP authorization. Follow [ChipDocs setup](NXP.md#chipdocs) only when the connection is approved. Limit queries to the public part, signal or clock in question and record the document revision and page. Local checks run independently. An authenticated ChipDocs query was outside the offline validation run.

## Run the RT1170 display example

For MIMXRT1170-EVKB **M7** and **RK055MHD091**, use the display brief to build the portrait RGB565 test card. It uses the SDK LCDIFv2 example with FlexSPI NOR and SDRAM.

```sh
uv run --locked fpoc check examples/rt1170-display.json --sdk "PATH"
uv run --locked fpoc init examples/rt1170-display.json --sdk "PATH"
uv run --locked fpoc build rt1170-display
uv run --locked fpoc status rt1170-display
```

The image is `output/rt1170-display/build/display.elf`. Follow the [hardware guide](RT1170.md) for board power, connectors, programming and visual verification. Confirm authorization before replacing an application. The pilot showed color bars, a moving marker and an increasing counter. No touch or sustained frame-rate claim was tested.

<img src="display-preview.png" width="230" alt="Host-rendered preview of the RT1170 portrait test card with color bars and a counter">
