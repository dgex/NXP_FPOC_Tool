# Recipe: UART protocol / command shell

- SDK queries: `S sdk find "lpuart interrupt ring buffer"`, `S sdk find "lpuart edma"`, `S sdk find "shell"`.
- Driver: `fsl_lpuart` (+ `fsl_lpuart_edma`); SDK `shell` component for command lines.
- Plan: TX `out`, RX `in`, RTS/CTS if used; RS-485 DE pin (`out`) and the transceiver in `ext_device`.
  Keep the debug console instance untouched; use another instance for the customer link.
- Integrate: interrupt + ring buffer (`LPUART_TransferStartRingBuffer`) for robust RX; frame parser
  in its own file; timeouts on every wait.
- Pitfalls: crossed TX/RX, console instance reused by mistake (RESERVED_DEBUG_CONSOLE), RX input
  buffer (MCX), baud clock source, RS-485 DE timing at end of frame (use TX-complete flag).
- Acceptance: `--send "ping\r"` and `--expect "pong"`; loop-back test with a jumper if no peer.
