# FPOC Forge - rules (full text)

1. **Facts have sources.** A pin, signal, voltage, address, clock or connector fact must come from:
   the pin database (`S hw check` names it), the SDK board files (`fpoc/board_profile.json`),
   `board_overrides.json` (each entry cites a schematic page / user-guide section), a document the FAE
   gave (cite file + page), or the chipdocs MCP. Memory is never a source. If none has it: ask the FAE
   (batched) or record it as unverified in the plan (`"verified": false`) - the HW report shows it.

2. **HW gate before code.** No file under `project/` exists before `S hw check` passes and the FAE
   approved (`S approve hw --answer "<their words>"`). The approval is bound to the hashes of
   `hw_plan.json` and `fpoc/board_profile.json`; `S status` shows `HW_GATE=stale` after any change,
   and `S scaffold` refuses. A waiver needs a written reason and is printed in the customer README.

3. **SDK is read-only.** Never write under the SDK. The project is a copy (`S scaffold`) or a
   freestanding import (MCUXpresso for VS Code), with provenance in `fpoc/provenance.json`.

4. **SDK-first code.** Start from the closest example (`S sdk find`). For each extra peripheral,
   take the call sequence from that peripheral's SDK `driver_examples` (`S sdk show <ex>` gives its
   files; read only its main .c). Confirm every API you call with
   `grep -n "<function>" <sdk>/.../fsl_<ip>.h` - APIs change between SDK versions. Pin and clock
   setup come from Config Tools / the Board Migrator generator / a real SDK `pin_mux.c` - then
   `S hw verify-pinmux` must pass. Never hand-type register addresses or mux values.

5. **Token discipline** - see `token_economy.md`. Short version: `S status` instead of history,
   `S sdk ...` instead of listing the SDK, `S build` digest instead of logs, page-range reads of PDFs.

6. **Bounded questions.** Ask the FAE: once at intake (one batched AskUserQuestion for every missing
   brief field), at the HW gate, and once at the bench ("board + probe connected?"). Material forks
   (two viable peripherals, a capability gap, a waiver) are asked too - one question, concrete
   options. Everything cosmetic: default + `S assume` + one-line announcement. Before asking, run
   `S find --topic <t>`: never re-ask a recorded decision.

7. **Honest scope.** Every `must` feature is delivered or listed in `brief.json` `limitations` with
   the reason and what it would take. No TODO/stub left in authored code (`S lint` L06). Acceptance
   statuses in the brief (`pass` / `fail` / `not tested`) reflect what was actually observed.

8. **Bench safety.** Flash/reset/power only after `S decide --topic hardware_connected --answer ...`.
   Never change jumpers/solder bridges in instructions without the board docs saying so (cite them).
   Never re-flash on resume without asking.

9. **Customer package.** `S deliver` must pass: no `scrub_terms`, no absolute user paths, notice
   included, wiring table present. The FAE reviews the package before sending; you never send it.

10. **Code style.** Follow the SDK example's style; ASCII-only comments; keep the SDK file layout
    (board.c/h, pin_mux.c/h, clock_config.c/h, app files); no dynamic allocation unless the
    example uses it; every blocking wait has a timeout in demo code that runs unattended.
