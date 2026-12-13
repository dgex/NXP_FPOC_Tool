# Stage 0 - intake

Goal: a complete `brief.json` and a working toolchain, with ONE question round to the FAE.

1. `S init --name <poc_name>` if not done. It writes `brief.json`, `hw_plan.json`,
   `board_overrides.json` templates in the workspace.
2. Fill `brief.json` from what the FAE already said (request, mail, customer spec they pasted or
   pointed to). Values you cannot get from them stay as the `<...>` placeholder.
3. `S status` -> `BRIEF=missing:<fields>`. Ask for ALL missing fields in ONE AskUserQuestion
   (concrete options where possible, e.g. boards that match the MCU). Record each answer in the
   brief; record choices with `S decide --topic <field> --answer "<verbatim>"`.
   - `demo_acceptance`: each item must be observable. Prefer a `console_regex` the bench step can check.
   - `soc`: the exact part number on the board (from the board user guide or the SDK manifest), not
     the family.
   - `scrub_terms`: ask once; internal code names / other customers. Empty list is fine.
4. `S env`. A missing required tool -> tell the FAE what to install (MCUXpresso for VS Code
   installs the toolchain/CMake/Ninja; LinkServer for MCU-Link probes). Do not install silently.
5. `S sdk index` (only the brief's board; add `--all-boards` only if the board is undecided).
   `BOARDS=` must show the board. If the board is not in the SDK: wrong SDK -> STOP and say so.
6. `S stage --set 1`.

Exit: `S status` shows `BRIEF=ok`, env pass, SDK index present.
