---
name: fpoc-sdk-scout
description: SDK scout for FPOC Forge - indexes a local MCUXpresso SDK once (classic 2.x or west-based) and answers "closest example", "which driver", "which pins do SDK examples use for this peripheral" in a few lines, so the agent never browses the SDK tree. Use when choosing a base example, looking up an SDK driver/API, or checking proven pin routes for an NXP board.
license: Proprietary - internal FAE tool
metadata:
  version: "0.1.0"
allowed-tools: Bash Read Grep
---

# FPOC SDK scout

`S` = `python <fpoc skill>/scripts/fpoc.py` (sibling `../fpoc/scripts/fpoc.py`), from the workspace root.

| Need | Command | Output |
|---|---|---|
| Build the index (once per SDK/board) | `S sdk index [--sdk PATH] [--board B] [--all-boards]` | flavor, version, #examples, drivers |
| Closest examples | `S sdk find "lpi2c dma"` | ranked lines: score, name, path, drivers, summary |
| One example | `S sdk show <name>` | its folders, sources, drivers, pins it muxes |
| Driver available? | `S sdk drivers lpadc` | `fsl_lpadc` or nothing |
| Proven pin routes | `S sdk proven LP_FLEXCOMM2` or `S sdk proven P4_0` | `pin|peripheral|signal <- examples` |

Rules
- Never `ls -R` / `find` / open folders of the SDK; if the index lacks something, re-index with
  the right `--board`, or grep ONE known file.
- API check before use: `grep -n "<function>(" <sdk>/devices/<dev>/drivers/fsl_<ip>.h` (classic) or
  `<sdk>/drivers/<ip>/fsl_<ip>.h` (west-based). Read +-15 lines, not the file.
- Choose the base example with the hardest peripheral of the POC; add easy peripherals from their
  `driver_examples` (read only the example's main .c).
- An SDK version change (new `VERSION`) means re-index and re-check APIs.
