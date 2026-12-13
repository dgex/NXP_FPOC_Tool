# Recipe: display / GUI

- SDK queries: `S sdk find "lvgl"`, `S sdk find "display"`, `S sdk find "touch"`, board demo apps for
  the NXP display modules supported by that board.
- Base: the LVGL/display example for the exact display module the customer uses (pins, timing and
  driver are already right there - proven routes).
- Plan: copy the example's pin set into hw_plan (verify with `S hw check`), backlight/reset pins.
- Integrate: run unchanged, then replace the GUI screens; keep framebuffer placement.
- Pitfalls: framebuffer in cacheable RAM without maintenance (RT), SDRAM build target needed for big
  framebuffers, FlexIO/LCDIC/eLCDIF choice is set by the module wiring, touch I2C address.
- Acceptance: FAE observes; console `FPS=\d+`.
