# Family pitfalls that cost bench time (verify specifics in the RM / SDK of the exact part)

## MCX N / MCX A (PORT + LP_FLEXCOMM / LPUART style)
- **Input buffer**: MCX PORT pins have an input buffer enable (PCR IBE). An input-function pin
  (UART RX, I2C SDA/SCL, GPIO input, SPI MISO) with IBE disabled reads nothing. `S hw verify-pinmux`
  checks it from the Config Tools YAML / port_pin_config_t.
- **LP_FLEXCOMM (MCX N)**: one instance runs one function (LPUART, LPSPI or LPI2C; a combined
  LPUART+LPI2C mode exists - check the RM). Pin roles are FCn_Px; which Px is TX/RX/SDA/SCL depends
  on the mode - take it from an SDK example using the same mode (`S sdk proven LP_FLEXCOMM<n>`).
- **Clocks and resets**: a peripheral needs its functional clock attached + divided
  (`CLOCK_AttachClk`, `CLOCK_SetClkDiv`/`CLOCK_SetClockDiv`) and may need its reset released
  (`RESET_ReleasePeripheralReset` / `RESET_PeripheralReset`) before the first register access, or a
  bus fault follows. Copy the exact calls from the SDK example of that peripheral (`S lint` L03/L04).
- **Multicore parts**: the POC runs on core 0 unless the brief says otherwise.
- **IO supply domains**: port groups are supplied by different VDD_Px rails - IO voltage is per
  port on the schematic.
- **ISP pin**: sampled at reset; an external pull-down can force ISP boot.

## i.MX RT10xx / RT11xx (IOMUXC style)
- **XIP from FlexSPI NOR**: code runs from the boot flash; never re-mux FlexSPI pins or change its
  clock from code executing in flash. The pin DB flags FlexSPI port-A pins (RESERVED_BOOT_FLASH) -
  confirm with the schematic.
- **Boot straps**: BOOT_MODE and BOOT_CFG pins (often shared with LCD/GPIO pins) are sampled at
  reset; external pull resistors there change the boot device.
- **D-cache + DMA**: buffers for eDMA/LCD/ENET must be in non-cacheable memory
  (`AT_NONCACHEABLE_SECTION...`) or use cache clean/invalidate (`S lint` L05).
- **I2C pads**: keep the pad settings the SDK example uses for LPI2C (open-drain, software input
  on) - copy its `IOMUXC_SetPinMux`/`IOMUXC_SetPinConfig` lines.
- **External SDRAM/HyperRAM**: initialised by the boot header (DCD/XMCD) of the matching build
  target; a target without it cannot use SDRAM.
- **Multicore RT11xx**: CM7 runs the POC; CM4 images need the multicore examples' structure.
- **Clock roots**: RT11xx peripherals use clock roots (`CLOCK_SetRootClock`), RT10xx use
  mux/dividers (`CLOCK_SetMux`/`CLOCK_SetDiv`) - copy from the SDK example.

## All
- Debug console instance/baud: `board.h` `BOARD_DEBUG_UART_*` must match the pins in `pin_mux.c`.
- SWD pins stay SWD; low-power modes can drop the debug connection - plan a recovery (ISP / boot pin).
