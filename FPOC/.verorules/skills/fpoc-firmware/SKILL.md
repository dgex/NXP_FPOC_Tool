---
name: fpoc-firmware
description: Implement MCUXpresso firmware from board-matched SDK examples and build it incrementally for MCX or i.MX RT.
---

Build the baseline in a trusted workspace with `python run.py build`. Work in firmware/ROLE. For legacy output/NAME projects supply NAME before the role or options and use build/ROLE.log. Use the shared SDK referenced by sdk.json or the existing project snapshot read-only. Keep all edits in the project. When available, use `mcuxpresso-tools` for example discovery or linker and image analysis. Keep the build in the CLI so compiler diagnostics remain in the project log. A driver seed inherits its own board port. The default console uses hello_world. Changing seed text after init does not regenerate files.

Compare only the relevant app.h, hardware_init.c, pin_mux.c, clock_config.c, prj.conf and CMake entries. When combining examples, keep one startup, clock tree, pin initialization path and interrupt owner. Bring over only required modules. Preserve source notices. Generate custom pin and clock files in the project using Config Tools when available. Check the build actually compiles them and trace initialization from main. Re-run [fit](../fpoc-fit/SKILL.md) on routing changes.

Start with reset and clocks, then one peripheral and the simplest functioning path. Add IRQ, DMA, RTOS or multicore coordination when required. Check clock frequencies and dividers, request routing and bounded waits. Verify i.MX RT DMA buffer reachability, cache coherency, boot memory and SDRAM initialization. Preserve console isolation.

FPOC checks the SDK release, West metadata and recorded board files. Same-version edits to other SDK dependencies can go undetected. Rebuild after a known driver, middleware or build script change affecting this firmware. Rebuild each working increment. Inspect only the first causal error and affected linker regions in logs/ROLE.log. Use a functional test that matches the request. Preserve the application protocol. Add no generic performance workload or logging protocol by default.

For a checked NXP plan use `python run.py generate ROLE` to stage Config Tools output separately. Inspect all warnings and compare the generated functions, active core, client clocks and pin settings with the retained board initialization. Never replace known-good board files wholesale. Verify the source list after rebuilding. See [integration details](https://github.com/dgex/NXP_FPOC_Tool/blob/main/FPOC/docs/NXP.md).
