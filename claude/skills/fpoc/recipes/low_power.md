# Recipe: low-power demo

- SDK queries: `S sdk find "power mode switch"`, `S sdk find "lowpower"`, `S sdk find "wakeup"`.
- Base: the SDK power-mode example of the board (it knows the board's measurement points/jumpers).
- Plan: wake-up source pin (`in`, button/RTC/LPTMR), current measurement jumper from the board guide (cite it).
- Integrate: reproduce the example's mode first, then add the customer's wake source and duty cycle.
- Pitfalls: debugger attached keeps domains on (measure without probe session), floating pins
  increase current, debug console clocks, SWD lost in deep modes -> plan recovery (ISP/boot pin).
- Acceptance: FAE reads the meter; console `WAKE src=...` after each wake-up.
