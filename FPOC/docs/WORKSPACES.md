# One FPOC per workspace

Open the intended parent directory and use /fpoc-installer once for [setup](INSTALL.md). Then send this message in your agent.

> $nxp-fpoc Create a new project called RT1170-Display.

Open the folder link returned by the skill. The installed skill creates RT1170-Display under the open parent folder. Include a different parent folder in your message if needed. Starting from an existing project creates a sibling workspace.

The new workspace is ready for documents before you select an SDK. The launcher uses the shared toolkit and Python environment. Each project gets its own brief, SDK attachment, agent context, firmware, logs, checks and document cache. Project names accept letters, digits, underscores and hyphens. The internal ID is lowercase.

## Start firmware

> Read AGENTS.md and use nxp-fpoc for this project. Confirm my SDK, core, board revision and display. Review the documents and trace the wiring before implementing the demo.

The agent confirms the SDK on every start or resume. It can offer an existing west workspace or [NXP SDK Builder](https://mcuxpresso.nxp.com/). During setup it uses the selected SDK for discovery and writes a draft in `.fpoc/plan.json`. For manual setup adapt an engine example, set its name to the printed ID and run these commands in the project.

```sh
python run.py check .fpoc/plan.json --sdk "/path/to/sdk"
python run.py init .fpoc/plan.json --sdk "/path/to/sdk"
python run.py index
python run.py check
python run.py build
python run.py status
```

After init edit `brief.json` and `firmware/ROLE/`. Discovery uses the read-only attachment in `sdk.json`. Inspect `logs/ROLE.log` and `build/ROLE.elf`. Status refreshes the marked section of PROJECT.md. Keep decisions and open questions outside that section. Changes to hardware.yaml invalidate the previous build and its bench evidence.

## Supply hardware references

Drop board, adapter, display and wiring files into the matching folders under hardware/. Put manuals, datasheets, errata and application notes in documents/. Under documentation.shared in hardware.yaml list individual file paths relative to the toolkit's configured FPOC_DOCS directory. For example, use the following structure with your own connector mapping and files.

```yaml
board: {model: BASE, revision: C}
extensions: [{model: ADAPTER, revision: A}]
display: {model: PANEL}
connections:
  - {from: BASE.J1, to: ADAPTER.J2}
  - {from: ADAPTER.J3, to: PANEL.J1}
documentation:
  mode: local-preferred
  shared:
    - devices/MCXN947/reference-manual.pdf
    - devices/MCXN947/datasheet.pdf
```

The library searches local files first, then the selected shared files. It supports PDF, TXT, Markdown, RST and CSV. Extracted PDF text is cached by content hash under .fpoc/. Inspect image-only sheets visually. The mode guides the agent's use of authorized ChipDocs. Choose local-only for offline work or automatic for ChipDocs-first device lookup with local fallback. The CLI searches locally in all modes.

```sh
python run.py library list
python run.py library search LCD_RESET
python run.py documents BASE C --pdf hardware/board/schematic.pdf
python run.py documents ADAPTER A --pdf hardware/extensions/adapter.pdf
python run.py trace BASE C LCD_RESET
```

For manuals too large to read whole, build a page index once. It is kept under `.fpoc/inputs_index/` by file hash, so unchanged files are skipped. Rerun `library index` until `complete` is true. PDF pages without text are reported as needing OCR.

```sh
python run.py library index
python run.py library query "LPUART4 baud" --top 5
python run.py library outline 90818-MCXN947SH.pdf --grep LPUART
python run.py library page 90818-MCXN947SH.pdf 7
python run.py library cite 90818-MCXN947SH.pdf 7
```

Include the netlist and BOM in the same registration when available. Re-register changed inputs. The agent reviews each connector hop and records unresolved physical assumptions. See [routing checks](NXP.md#trace-the-physical-board).

## Reopen or move a project

Open the project folder and run `python run.py status` after initialization. If the toolkit moves, update the absolute engine path in `.fpoc/workspace.json`. If the SDK moves, confirm the replacement and run `python run.py attach-sdk --sdk PATH --replace` and rebuild. The SDK attachment and local document folders are Git-ignored. Back up private inputs separately.

For older projects use the original toolkit commands with a project name under `output/NAME`. Existing snapshots and attachments continue to work there.
