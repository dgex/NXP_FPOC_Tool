# Stage 4 - bring-up on the board

Activate `fpoc-bringup` (bench section).

1. `S find --topic hardware_connected`; if absent ask ONCE: "Board <board> and its probe connected
   to this PC (and the external hardware wired per the approved table)?" Options: Yes / No - build
   only. Record with `S decide --topic hardware_connected --answer "<verbatim>"`. "No" -> record
   `S decide --topic bench --answer skipped`, set every acceptance status to `not tested`, go to stage 5.
2. Flash tool/device once: `S flash --list --filter <part>` -> `S config --set flash_device=<exact name>`
   (and `flash_tool=` if several are installed). Then `S flash`.
3. Console: `S serial --list` once, `S config --set serial_port=<port>` if ambiguous. For each
   `demo_acceptance` item with a `console_regex`: `S serial --expect "<regex>" --timeout 10`
   (add `--send` for a command). Items without a regex: ask the FAE to observe, record the answer.
4. No output / wrong output / fault: follow the triage order in `fpoc-bringup` (console config ->
   clocks/resets -> pins -> fault registers `S fault ...`). Budget 5 iterations / 30 min, then STOP
   and report with evidence.
5. Update each acceptance `status` in `brief.json` with what was observed. `S stage --set 5`.
