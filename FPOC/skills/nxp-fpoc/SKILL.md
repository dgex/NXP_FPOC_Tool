---
name: nxp-fpoc
description: Create a new FPOC project or empty workspace by name, or start or resume MCX and i.MX RT firmware with the local MCUXpresso SDK. Use when the user asks to create an FPOC project, start firmware, resume an FPOC, build a demo for an NXP EVK or FRDM board, or says run nxp-fpoc.
license: See NXP-NOTICE.md for bundled NXP components
compatibility: Windows, Linux or macOS with Python 3.11+ and the five FPOC skills. Hardware operations require J-Link MCP.
metadata:
  version: "0.15.0"
allowed-tools: Bash(command:*) Read Write Glob Grep AskUserQuestion mcp__chipdocs__* mcp__mcuxpresso-tools__* mcp__jlink__check_setup mcp__jlink__set_device
---

# NXP FPOC

The installed toolkit root is `nxp-fpoc/scripts/` in the user skills directory. Resolve it from the loaded skill. For a source checkout use the repository root. For existing projects retain the engine in `.fpoc/workspace.json`.

## Ground rules

- Run every terminal step yourself with a shell command. Keep the conversation on project choices and results. Never ask the user to run scripts or paste command output. If you cannot run shell commands, explain the missing capability and ask for a workspace where you can.
- The toolkit root is the folder that contains `run.py`, `install.py` and `AGENTS.md`. A project workspace has its own `run.py` and `AGENTS.md`. Resolve its absolute path first and run every command from there. Use absolute paths in commands. Do not use `~` or `$HOME`.
- Assume Windows with cmd.exe unless the shell shows otherwise. If `python` is not found, use `py -3` (Windows) or `python3` and keep that interpreter for every command. Commands below are written as `python run.py ...`.
- Load one other FPOC skill at the point of use: fpoc-installer, fpoc-fit, fpoc-firmware or fpoc-debug. If the client cannot load a skill by name, read the sibling `NAME/SKILL.md` in the same skills directory.
- Limit MCP use to the Board Migrator servers `chipdocs`, `mcuxpresso-tools` and `jlink`, only those the client exposes and only with user authorization. The CLI works without them.

## Create a project

1. Check for a configured toolkit with `python run.py nxp`. If setup is missing, use /fpoc-installer first. Ask for the project name only if it is missing.
2. Run `python run.py new NAME` in the toolkit or current project. Pass the name as one literal argument. Pass `--parent DIR` with the requested parent, otherwise use the original open folder for a fresh install or the current project parent for a sibling. Never create projects under installed skills.
3. If setup is missing, use the fpoc-installer skill in the toolkit, then retry after the user approves setup.
4. On a name collision, offer to resume the existing project or choose a different name.
5. Read the returned project's `AGENTS.md`. Verify `PROJECT.md`, `hardware.yaml`, `hardware/` and `documents/` exist. Return a clickable link to the folder.
6. If the user asked only for the workspace, stop here. If firmware was requested, continue in that folder. For an existing workspace, use that folder directly. Use the shared engine for skills and examples.

## Start or resume firmware

1. Run `python run.py doctor` once to find the configured SDK path and release. **Always ask and wait before starting or resuming firmware**, even if a compatible SDK is installed or the request names a version. Ask "Which MCUXpresso SDK release and workspace should this FPOC use read-only?" Show the detected option if any, offer another local workspace or an extracted SDK, and mention NXP SDK Builder (https://mcuxpresso.nxp.com/). In the same message ask for any missing board variant, core, behavior, peripherals and wiring. Never infer consent from the tutorial or settings.
2. Require a trusted west workspace with `.west/config`, the manifest, `mcuxsdk/MCUX_VERSION`, CMake support and examples. IDE-only ZIPs may lack these. If missing, offer NXP's west manifests (https://github.com/nxp-mcuxpresso/mcuxsdk-manifests) and the fpoc-installer skill. Wait for a valid selection. Set the `FPOC_SDK` environment variable for discovery commands to the confirmed workspace and run `python run.py index`. Use the fpoc-fit skill for board and pin checks before selecting the port.
3. In the project folder write `.fpoc/plan.json` with the lowercase project ID, confirmed SDK release, goal and one target per board. Use the engine's `examples/mcx-uart.json` for the structure. Omit checks for ordinary firmware. Run `python run.py check .fpoc/plan.json --sdk "PATH"` and resolve conflicts. Stop on failure.
4. **Show the build plan and wait for approval before `init`.** In one short message list: board variant, revision and core; SDK release and workspace; seed example and port; each peripheral with its pins and wiring; behavior to implement; planned firmware changes; the test (build-only or hardware); unresolved assumptions. Ask "Approve this plan, or tell me what to change." On a change, update `plan.json`, rerun `check` and show the plan again. Never infer approval from the original request, the tutorial or settings. After approval run `python run.py init .fpoc/plan.json --sdk "PATH"`. Stop on failure.
5. On resume, offer the release and workspace recorded in `sdk.json`. After confirmation, run `python run.py attach-sdk --sdk "PATH"` for a missing attachment. Add `--replace` for a moved SDK or a reviewed manifest change. Rebuild and repeat required bench checks after reattachment or relevant dependency changes. Use a new project for another SDK release.
6. Read `PROJECT.md`, `hardware.yaml` and the output of `python run.py status`. Run `check` before editing. Use `index`, `find BOARD QUERY` and `cite sdk RELATIVE_PATH TERM` with the attached read-only SDK. For legacy `output/NAME` projects, work from the toolkit, use the snapshot or attachment there, append NAME to project commands and `--project NAME` to discovery commands, and check `output/NAME/brief.json`.
7. Use the fpoc-firmware skill to implement and compile the approved plan. On resume, show a plan for new or changed behavior as in step 4 and wait for approval before editing. If fit or build results force a different port, pin, clock or behavior, stop and ask for approval of the change. Load the fpoc-debug skill only on failure or for board bring-up. In `PROJECT.md` (legacy `NOTES.md`) keep the selected port, routing evidence, decisions and next unverified step in under ten lines. Skip raw logs.
8. Before any hardware test ask "Is the EVK connected and do you authorize programming it? Answer Ready or Skip hardware testing." On Ready, run `python run.py probe` and follow fpoc-debug for the selected backend. Resolve missing or ambiguous USB probes first. Then confirm the client exposes the `jlink` MCP server and run its `check_setup` tool. Use the selected backend schema for `set_device` and match the role, board, core and serial. If `jlink` is missing or `check_setup` reports a blocker, stop hardware work, offer the fpoc-installer skill to complete the J-Link setup (read the `jlink` section of `docs/SETUP.md` under the toolkit root) and report the FPOC as build-only. Flash and debug only through `jlink`, following the fpoc-debug skill. Record the decision and the probe used in `PROJECT.md`.

## Report

Return the project and ELF paths, the behavior implemented, the tests actually run and any unresolved hardware assumptions. A compiled starter alone does not demonstrate a requested feature.