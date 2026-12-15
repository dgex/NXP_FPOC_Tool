---
name: fpoc-fit
description: Check the exact MCX or i.MX RT board, package, SDK port, pin mux, clocks and resource conflicts before selecting or changing firmware routes. Use when choosing a board port or SDK example, checking pins, wiring, schematics or connectors, resolving pin or peripheral conflicts, or before any routing change.
license: See NXP-NOTICE.md for bundled NXP components
compatibility: Windows, Linux or macOS with Python 3.11+ and the five FPOC skills. Hardware operations require J-Link MCP.
metadata:
  version: "0.14.0"
allowed-tools: Bash(command:*) Read Write Glob Grep AskUserQuestion mcp__chipdocs__* mcp__mcuxpresso-tools__*
---

# FPOC fit check

The installed toolkit root is `nxp-fpoc/scripts/` in the user skills directory. Resolve it from the loaded skill. For a source checkout use the repository root. For existing projects retain the engine in `.fpoc/workspace.json`.

Run shell commands yourself from the toolkit root or project workspace: the folder that contains `run.py`. Use absolute paths. Do not use `~` or `$HOME`. If `python` is not found, use `py -3` (Windows) or `python3`. Commands below are written as `python run.py ...`.

## 1. Find the port and evidence

1. Run `python run.py find BOARD "peripheral mode" --limit 3`. In a single-project workspace, run `python run.py index` after the SDK is attached. Re-index after SDK changes.
2. For a legacy `output/NAME` project, run `python run.py index --project NAME` and append `--project NAME` to the `find` and `cite sdk` commands.
3. Search local references with `python run.py library search TERM`, including when ChipDocs lacks coverage. For a large manual, run `python run.py library index` once (rerun until it reports complete), then use `library query TERMS`, `library outline DOC --grep TEXT` and `library page DOC N` to read single pages.
4. Check each document and page you cite with `python run.py library cite DOC N`, or `python run.py library check-citations FILE.json` for recorded evidence.
5. Follow the documentation mode in `hardware.yaml`. Trace each adapter and display connection separately.
6. Match EVK vs EVKB vs EVKC and the exact `@core`. Confirm a local CMake project and a compatible memory configuration. Select a supported `driver_examples` subdirectory, or the default console board port as a baseline only.

## 2. Check pins and nets

- Run `python run.py pin BOARD_NAME PAD` for the package ball and candidate signals.
- Run `python run.py trace BOARD_NAME REVISION TERM` to check nets, BOM and schematic pages. A PDF hit is only a lead. A peripheral name alone can match an unrelated trigger. Specify the exact instance and signal.
- For a checked brief, use `examples/mcx-checked.json` or `examples/rt1170-checked.json` and the integration guide (https://github.com/dgex/NXP_FPOC_Tool/blob/main/FPOC/docs/NXP.md).

## 3. Remote lookup (optional)

The `chipdocs` MCP server is optional. When remote lookup is authorized, the documentation mode permits it and the client exposes `chipdocs`, use its read-only tools to verify unresolved facts. Query one public NXP part, signal or clock at a time. Record the returned document revision and page. Never send customer netlists, identifiers, code or schematics. If `chipdocs` is unavailable, use approved local evidence and label the uncertainty. Stop on conflicting evidence for the affected route.

## 4. Run the check

1. Run `python run.py check BRIEF.json`. Resolve blocked results before building. Use the reported `pin_source` and line numbers.
2. For a specific fact, run `python run.py cite sdk RELATIVE_PATH TERM`.
3. Record the exact BOARD_NAME and Config Tools `package_id` where known. Verify them independently against the physical board. A USB probe ID cannot identify the panel, populated links or package.

## 5. Resource and routing rules

- In `resources`, assign one owner per exclusive pad, peripheral, DMA channel and timer, including the active debug console. Confirm the selected core's `app.h`, `hardware_init.c` and `clock_config.c`. Resolve conditional macros and calls.
- On MCX, verify the Flexcomm function and TX/RX selection. On i.MX RT, verify pad mux, input daisy, drive settings and boot-memory routing.
- Use `seed_pins` for settings expected in the SDK example. ALT numbers alone cannot establish signal direction.
- For new wiring, trace connector -> schematic net -> package pad -> mux -> peripheral, and back. Check the rail, pullups, solder bridges, sensors and probe connections. Record the document revision and sheet in the review. Inspect diagrams visually when text is inconclusive.
- For FRDM-MCXN947, check U6 and R55/R56 before using P1_16/P1_17. See the wiring reference in `examples/uart-pair.json`. Never transplant a route to a different revision without checking it.

## When facts are missing

Continue portable code and build work. Leave the route unresolved for hardware use. Never infer physical wiring from a successful compile.