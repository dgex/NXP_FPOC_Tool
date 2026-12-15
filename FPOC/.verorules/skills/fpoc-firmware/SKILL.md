---
name: fpoc-firmware
description: Implement MCUXpresso firmware from board-matched SDK examples and build it incrementally for MCX or i.MX RT. Use after an approved FPOC build plan to write, port or combine SDK example code, fix compiler warnings, run the quality gate, record deviations or generate Config Tools pin and clock files.
license: See NXP-NOTICE.md for bundled NXP components
compatibility: Windows, Linux or macOS with Python 3.11+ and the five FPOC skills. Hardware operations require J-Link MCP.
metadata:
  version: "0.14.0"
allowed-tools: Bash(command:*) Read Write Glob Grep AskUserQuestion
---

# FPOC firmware

The installed toolkit root is `nxp-fpoc/scripts/` in the user skills directory. Resolve it from the loaded skill. For a source checkout use the repository root. For existing projects retain the engine in `.fpoc/workspace.json`.

Run shell commands yourself from the toolkit root or project workspace: the folder that contains `run.py`. Use absolute paths. Do not use `~` or `$HOME`. If `python` is not found, use `py -3` (Windows) or `python3`. Commands below are written as `python run.py ...`.

## 1. Baseline

1. Build the baseline in a trusted workspace with `python run.py build`. Work in `firmware/ROLE`. For legacy `output/NAME` projects, pass NAME before the role or options and use `build/ROLE.log`.
2. Use the shared SDK referenced by `sdk.json`, or the existing project snapshot, read-only. Keep all edits in the project.
3. The `mcuxpresso-tools` MCP server is optional. When the client exposes it, use it for example discovery or linker and image analysis. Otherwise use `python run.py find` and read the files directly. Keep the build in the CLI so compiler diagnostics stay in the project log.
4. A driver seed inherits its own board port. The default console uses hello_world. Changing seed text after `init` does not regenerate files.

## 2. Combine examples

- Compare only the relevant `app.h`, `hardware_init.c`, `pin_mux.c`, `clock_config.c`, `prj.conf` and CMake entries.
- When combining examples, keep one startup, clock tree, pin initialization path and interrupt owner. Bring over only required modules. Preserve source notices.
- Generate custom pin and clock files in the project with Config Tools when available. Check that the build actually compiles them and trace initialization from `main`.
- Re-run the fpoc-fit skill on any routing change.

## 3. Build up incrementally

1. Start with reset and clocks, then one peripheral and the simplest working path. Add IRQ, DMA, RTOS or multicore coordination only when required.
2. Check clock frequencies and dividers, request routing and bounded waits. On i.MX RT, verify DMA buffer reachability, cache coherency, boot memory and SDRAM initialization. Preserve console isolation.
3. FPOC checks the SDK release, West metadata and recorded board files. Same-version edits to other SDK dependencies can go undetected. Rebuild after a known driver, middleware or build script change that affects this firmware.
4. Rebuild each working increment. Inspect only the first causal error and the affected linker regions in `logs/ROLE.log`.
5. Use a functional test that matches the request. Preserve the application protocol. Add no generic performance workload or logging protocol by default.

## 4. Quality gate

1. Run `python run.py guidelines` before writing new code. It joins the NXP embedded C guideline with the project's `guidelines/` files into `checks/effective_guidelines.md`; later files win. Follow it, and match the existing style in seeded files.
2. After each working build, run `python run.py quality`. It runs three NXP Board Migrator checks on `firmware/ROLE`:
   - The stub scan blocks TODO, FIXME, placeholder comments, empty bodies and constant returns.
   - The warning gate blocks every compiler warning attributed to the project.
   - The registration check blocks a source file that CMake did not compile.
   Findings already in the seeded SDK example or FPOC starter are reported as inherited and do not block.
3. Fix the code or register the file, rebuild and rerun. Waive an intentional empty function with `/* boardmig: allow-empty reason="..." */` and an intentionally unbuilt file with `/* boardmig: not-built reason="..." */`.
4. Never silence a warning in the build flags. When a warning must stay, add a record to `deviations/ROLE/deviations.md` (rule, file, line, flag, rationale, risk, milestone), show it to the user with `python run.py deviations list` and wait. Record only the user's own answer, verbatim, with `python run.py deviations approve D-001 --answer "..."`. An edited record needs approval again.

## 5. Config Tools output

For a checked NXP plan, run `python run.py generate ROLE` to stage Config Tools output separately. Inspect all warnings and compare the generated functions, active core, client clocks and pin settings with the retained board initialization. Never replace known-good board files wholesale. Verify the source list after rebuilding. Integration details: https://github.com/dgex/NXP_FPOC_Tool/blob/main/FPOC/docs/NXP.md