---
name: nxp-fpoc
description: Create or resume an MCX or i.MX RT firmware proof of concept with the local MCUXpresso SDK. Use for an FAE bringing up a board or adapting an SDK example.
---

Work from the workbench root. CLI commands below follow `uv run --locked fpoc`. Load one linked skill at the point of use.

1. Resume by project_status(name) or `status NAME`, output/NAME/brief.json and the last decision in NOTES.md. Keep the user's existing sources intact.
2. For new work, identify the behavior to demonstrate, physical board variant, core, attached devices, electrical connections and SDK. Ask together only for unresolved choices that change implementation. Run preflight or `doctor` once. Use [board and pin checks](../fpoc-fit/SKILL.md) before selecting the port.
3. Write briefs/NAME.json using examples/mcx-uart.json for structure only. Keep project name, goal, SDK and one target per board. Use only supported seed paths. Omit checks for ordinary firmware. Run check_board(brief_file) or `check briefs/NAME.json`. Resolve conflicts. Call start_project or `init briefs/NAME.json`. Continue in output/NAME.
4. Use [firmware](../fpoc-firmware/SKILL.md) to implement and compile the requested behavior. Load [debug](../fpoc-debug/SKILL.md) only on failure or for board bring-up. In NOTES.md keep the selected port, routing evidence, decisions and next unverified step under ten lines. Skip raw logs.

Return project and ELF paths, behavior implemented, tests actually run and unresolved hardware assumptions. A compiled starter alone does not demonstrate a requested feature.
