---
name: fpoc-deliver
description: Packages an FPOC Forge proof of concept for the customer - firmware without build output, prebuilt binary, README with wiring table, acceptance results, limitations and notice, and the HW check report - and blocks leaks (internal names, absolute paths, confidentiality markings) before zipping. Use for stage 5 of an FPOC or when an FAE asks to package/hand over a POC.
license: Proprietary - internal FAE tool
metadata:
  version: "0.1.0"
allowed-tools: Bash Read Write Edit
---

# FPOC deliver

`S` = `python <fpoc skill>/scripts/fpoc.py` (sibling `../fpoc/scripts/fpoc.py`), from the workspace root.

1. Make `brief.json` honest: each `demo_acceptance[].status` = pass / fail / not tested (what was
   observed), `limitations` = every must-feature not delivered + accepted risks + what was not
   tested, `out_of_scope` as agreed.
2. Final `S build` and `S lint` on the code being shipped.
3. `S deliver --version v<N>` builds `deliver/<name>_fpoc_v<N>/` and the zip:
   - `firmware/` (SDK absolute paths replaced by `SdkRootDirPath`), `binaries/<elf>`,
     `docs/hw_check_report.md`, `README.md` from `templates/README.customer.md`.
   - Checks: D02 scrub term = ERROR (no zip); D01 absolute path, D03 confidentiality marking,
     D04 TODO/FIXME, D05/D06 process gaps = WARN (also written into the README "Process notes").
4. Read the generated README once; fix wording that over-promises. Keep the notice.
5. Report to the FAE: zip path, acceptance table, limitations, waivers. The FAE reviews and sends.

Customising the README: edit `templates/README.customer.md` (placeholders `{{NAME}}`, `{{WIRING}}`,
`{{ACCEPTANCE}}`, `{{LIMITATIONS}}`, ...). Keep the notice section.
