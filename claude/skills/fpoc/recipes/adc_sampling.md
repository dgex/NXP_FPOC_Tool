# Recipe: ADC sampling

- SDK queries: `S sdk drivers adc` (tells `fsl_lpadc` vs `fsl_adc` / `fsl_adc_etc`),
  `S sdk find "lpadc polling"`, `S sdk find "adc interrupt"`, `S sdk find "lpadc trigger"`.
- Plan: analog pins `direction: analog` with `max_input_v` (divider if above VREF), `vref_v` in overrides.
- Integrate: start from the polling example, then hardware trigger (timer/PWM) + DMA/FIFO for
  fixed-rate sampling; convert with the real VREF and resolution from the driver config.
- Pitfalls: ADC channel side (A/B) and command/trigger setup on LPADC, calibration call before use
  (examples show it), sample time vs source impedance, ADC clock attach/divider.
- Acceptance: print raw + volts at 1 Hz (`ADC=\d+ V=\d\.\d{2}`); with a known reference (pot ends 0 V / VREF).
