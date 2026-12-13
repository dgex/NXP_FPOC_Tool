# Stage 1 - HW plan + HW gate

Activate the `fpoc-hw-guard` skill and follow it. Summary of the stage:

1. `S board extract` -> `fpoc/board_profile.json` (debug console pins, LEDs, buttons, board.h).
   If `HEADERS=MISSING`: ask the FAE for the board schematic / user guide (or use what they gave),
   and fill `board_overrides.json` `headers` for the connector(s) the POC uses, each with its source.
   Re-run `S board extract`.
2. Open the matching recipe in `recipes/`. Use `S sdk proven <ip>` to see which pins the SDK
   examples already use for that peripheral on this board - prefer those (they are proven routes).
3. Write `hw_plan.json` (one entry per signal; format in `fpoc-hw-guard`). External devices: take
   voltage, pull-ups, address, timing from their datasheet pages (cite them in `ext_device`).
4. `S hw check`. Fix every ERROR (max 3 rounds), review every WARN. A WARN you accept stays in the
   report; an ERROR you cannot fix needs a waiver with a reason the FAE agrees with.
5. HW GATE - present to the FAE in this compact form, then STOP:
   - the wiring table (signal, MCU pin, header, peripheral/signal, connects to),
   - ERROR=0, the WARN list (one line each), waivers, unverified facts,
   - the chosen SDK base example (from `S sdk find`),
   - question: "Approve this hardware plan?" options: Approve / Change something.
6. On approval: `S approve hw --answer "<verbatim answer>"` (moves to stage 2).
   On change: edit the plan, back to step 4.
