# Recipe: I2C sensor read

- SDK queries: `S sdk find "lpi2c polling master"`, `S sdk find "i2c sensor"` (board demo apps
  often already read an on-board sensor - reuse it), `S sdk proven LPI2C` / `S sdk proven LP_FLEXCOMM`.
- Driver: `fsl_lpi2c` (MCX, RT). MCX N: the I2C runs on an LP_FLEXCOMM instance in I2C mode.
- Plan: SDA (`bidir`, `mode: i2c`), SCL (`out` or `bidir`, `mode: i2c`), `pullup` source, sensor
  `ext_voltage_v`, optional INT pin (`in`). Check address conflicts with `onboard_devices`.
- Integrate: base = sensor demo or `lpi2c_polling_b2b_master`; use `LPI2C_MasterTransferBlocking`
  with register-address subaddress; probe with a WHO_AM_I/ID read first and print it.
- Pitfalls: missing pull-ups (NAK on everything), 7-bit vs 8-bit address in the datasheet, MCX input
  buffer on SDA/SCL, blocking calls without timeout if the bus is stuck (add a bus-recovery: 9 SCL clocks via GPIO).
- Acceptance: console regex for the ID (`ID=0x60`) and a periodic value line (`T=\d+\.\d`).
