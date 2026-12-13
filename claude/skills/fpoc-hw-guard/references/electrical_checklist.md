# Electrical checklist (answer each from documents, not memory)

For every external connection in the plan:

- **IO voltage**: which supply powers the MCU pin's IO bank on THIS board (schematic: VDD_Px /
  NVCC_xxx net) and what level the external part drives. Different -> level shifter or a part
  variant. Assume pins are NOT 5 V tolerant unless the datasheet pin table says so.
- **Who drives at reset**: pins are inputs/high-Z after reset until `pin_mux` runs; external pull
  resistors on boot-strap pins (BOOT_MODE, BOOT_CFG, ISP) can change the boot mode.
- **I2C**: one pull-up pair per bus (module, board or external), value for the bus speed
  (typ. 2.2k-4.7k at 100/400 kHz), address conflicts with on-board I2C devices (board_overrides
  `onboard_devices`).
- **SPI**: mode (CPOL/CPHA), max clock of the device, CS polarity, MISO shared with other devices.
- **UART**: crossed TX/RX, RS-232/RS-485 transceivers for anything off-board, flow control pins.
- **CAN**: transceiver + 120 ohm termination at both bus ends; STB/EN pin of the transceiver.
- **ADC**: input range <= VREF; source impedance vs sample time; anti-alias RC; analog ground.
- **Loads**: LEDs/relays/motors via a driver; respect the pin drive-strength table; flyback diode on coils.
- **Power**: who powers the external module (board 3V3/5V rail current budget), common ground.
- **Shared on-board functions**: a header pin may also go to an on-board sensor, LED, button or
  solder bridge - the board profile and the schematic tell; on-board loads change levels and timing.
