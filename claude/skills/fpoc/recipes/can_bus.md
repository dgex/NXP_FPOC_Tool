# Recipe: CAN / CAN FD

- SDK queries: `S sdk find "flexcan loopback"`, `S sdk find "flexcan interrupt"`, `S sdk find "canfd"`.
- Driver: `fsl_flexcan` (check `S sdk drivers flexcan`); CAN FD only on instances that support it (RM).
- Plan: TX `out`, RX `in`, `transceiver` named (with STB/EN pin if any), termination noted;
  or `mode: loopback` for a board-only demo.
- Integrate: loopback example first (proves clocks/driver), then real bus at the customer bitrate;
  compute timing with the SDK helper (`FLEXCAN_CalculateImprovedTimingValues` /
  `FLEXCAN_FDCalculateImprovedTimingValues` where available - grep the header).
- Pitfalls: no transceiver/termination, transceiver in standby, wrong CAN clock source -> bitrate off,
  RX input buffer (MCX).
- Acceptance: `RX id=0x123` lines, or loopback `PASS`.
