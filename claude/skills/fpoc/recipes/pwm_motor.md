# Recipe: PWM / motor control

- SDK queries: `S sdk find "pwm"`, `S sdk find "ctimer pwm"`, `S sdk find "sctimer pwm"`,
  `S sdk find "qdc"` / `"enc"` (encoder), `S sdk find "motor"` (board MC examples / RTCESL).
- Driver: `fsl_pwm` (FlexPWM), `fsl_ctimer`, `fsl_sctimer`, `fsl_qtmr` - check with `S sdk drivers`.
- Plan: PWM outputs `out` with `current_ma` of the load (gate driver input, not the motor!),
  fault input `in`, encoder A/B `in`. Motor power is never from MCU pins.
- Integrate: start from the PWM driver example; fix frequency, dead-time (half-bridge), fault input
  polarity; for BLDC/PMSM point the FAE to NXP motor-control SDK examples / tooling if in the SDK.
- Pitfalls: dead-time missing -> shoot-through, fault pin floating, PWM clock source, output
  polarity at reset (gate driver enable pin defaults).
- Acceptance: scope/logic analyzer frequency+duty by the FAE, console `DUTY=\d+%`.
