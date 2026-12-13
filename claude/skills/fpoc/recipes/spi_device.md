# Recipe: SPI device

- SDK queries: `S sdk find "lpspi polling master"`, `S sdk find "lpspi edma"`, `S sdk proven LPSPI`.
- Driver: `fsl_lpspi` (+ `fsl_lpspi_edma` for DMA). MCX N: LP_FLEXCOMM in SPI mode (exclusive).
- Plan: SCK/SDO/SDI (`in`)/PCS, device `ext_voltage_v`, SPI mode and max clock from the datasheet.
- Integrate: start polling, then DMA if throughput matters; read the device ID register first.
- Pitfalls: CPOL/CPHA, PCS polarity, MISO input buffer (MCX), DMA buffers in non-cacheable RAM (RT),
  `PCSContinuous` for multi-byte frames, baud above device max.
- Acceptance: ID print + data integrity check (write/read-back for flash: `VERIFY OK`).
