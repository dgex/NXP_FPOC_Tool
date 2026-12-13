# FPOC Forge 0.1 - Fast Proof Of Concept for NXP MCX / i.MX RT

An agent skill pack for FAEs: from a customer use case to a working, demonstrable firmware on an
NXP board, in hours, **without hardware mistakes and without burning tokens**. It works with
Claude Code and GitHub Copilot (Agent Skills format), and builds on ideas from NXP's Board Migrator.

```
customer ask ──► 0 intake ──► 1 HW plan ══HW GATE══► 2 scaffold ──► 3 build ──► 4 bench ──► 5 deliver ──► zip for customer
                 brief.json    hw_plan.json  (FAE)     SDK example     digest+lint   flash+console   README+wiring+notice
```

## Why it is fast, safe and cheap

| Goal | How |
|---|---|
| **No hardware mistakes** | `hw check` validates every planned pin against a pin legality database, the board's own pin usage (extracted from the SDK board files), the schematic connector map, and electrical rules (IO level, I2C pull-ups, CAN transceiver, ADC range, pin current, FLEXCOMM mode clash, SWD/boot-strap/crystal/boot-flash pins). ERRORs block the HW gate; waivers need a written reason and appear in the customer README. After pin_mux.c exists, `hw verify-pinmux` checks it matches the plan (incl. the MCX input-buffer trap). `lint` catches ISR names missing from the vector table, missing clock attach / reset release, cacheable DMA buffers on RT, float printf. |
| **Fast** | Starts from the closest SDK example (ranked lookup), 9 recipe cards for typical POC shapes, only 2 stops for the FAE (intake batch + HW gate) and one bench question, scripted build/flash/console checks against acceptance regexes, one-command customer package. |
| **Few tokens** | The SDK is indexed once (no tree browsing); build logs become a 10-line digest; `status` replaces chat history on resume; per-stage instructions are ~2.2k words (vs ~9-14k words for a Board Migrator phase, measured on the 1.0.0 package); scripts print KEY=VALUE only. |
| **Quality** | No invented facts (every fact has a source), SDK-first code with API checks against the installed SDK version, honest acceptance statuses and limitations, leak checks before zipping. |

## What is in the package

```
fpoc-forge/
  install.py                     copies the skills into ~/.claude/skills or ~/.copilot/skills
  skills/
    fpoc/                        orchestrator: SKILL.md, stage_0..5, rules, token economy, recipes, templates
      scripts/fpoc.py            single CLI; fpoclib/ = stdlib-only Python modules
    fpoc-hw-guard/               HW plan procedure, electrical checklist, MCX/RT pitfalls
    fpoc-sdk-scout/              SDK index + lookups
    fpoc-bringup/                build / flash / console / fault loop with budgets
    fpoc-deliver/                customer package + README template
  tests/                         end-to-end tests on a synthetic SDK (+ optional real pin data)
  docs/ARCHITECTURE.md           design, data contracts, relation to Board Migrator
```

## Install

```bash
python fpoc-forge/install.py            # Claude Code
```

```bash
python fpoc-forge/install.py --copilot  # GitHub Copilot
```

Restart the agent / reload VS Code. Prerequisites: Python 3.8+, the MCUXpresso SDK for the board,
Arm GNU toolchain + CMake (+ Ninja) - MCUXpresso for VS Code installs them. Optional: LinkServer or
J-Link or pyOCD (flash), `pip install pyserial` (console capture).

**Pin data:** FPOC Forge ships no pin tables of its own. It uses, in order: `FPOC_PINDB_DIR`, an
installed **Board Migrator** `pin-clock-config` skill (full MCX / RT coverage - recommended), the
SDK's `fsl_iomuxc.h` (i.MX RT, full coverage), or the pins used by SDK examples (partial; unknown
pins are reported as unverified, never as legal).

## Use

In the agent chat, from an empty workspace folder:

> Start an FPOC: ACME wants to read a BME280 over I2C on FRDM-MCXN947 and print temperature every
> second. SDK is in `C:\nxp\SDK_2_16_FRDM-MCXN947`.

The agent runs `fpoc.py init`, asks once for missing brief fields, indexes the SDK, proposes the
hardware plan + wiring table, **stops for your approval**, then scaffolds, builds, flashes (after you
confirm the board is connected), checks the console against the acceptance criteria and packages
`deliver/<name>_fpoc_v1.zip`.

Resume any time in a new session: "continue the FPOC" -> the agent runs `fpoc.py status`.

The CLI also works by hand, e.g. a quick wiring sanity check for a customer question:

```bash
python ~/.claude/skills/fpoc/scripts/fpoc.py hw check
```

## Relation to Board Migrator

| | Board Migrator 1.0 | FPOC Forge 0.1 |
|---|---|---|
| Job | port an existing product from another vendor's board | build a new demo/POC from a use case |
| Depth | 10 phases, 21 rules, hash-chained journal, fidelity reconciliation | 6 stages, 10 rules, light state file |
| User stops | launch notice, config sign-off, plan gate, every milestone | intake batch, HW gate, bench check |
| Reuses from BM | - | pin database (auto-detected), Config Tools generator via `pin_info.json`, runtime-debug skills; ideas: artifact gates, SDK index, read-only SDK, digest outputs, debug budget |

Use Board Migrator when the customer brings a full product to port; use FPOC Forge for the demo
that wins the socket. Both can be installed side by side.

## Tests

```bash
python -m unittest discover -s fpoc-forge/tests -v
```

15 tests: SDK indexing (classic and west-based layouts), i.MX RT pin data from `fsl_iomuxc.h`, board profile extraction (wrapped YAML), HW check
catching 13 classes of mistakes, waivers and gate staleness, scaffold path rewriting, build digest
and hints, lint rules (macro-resolved ISR names), pin_mux verification, fault decoding, packaging
leak checks. Set `FPOC_TEST_REAL_PINDB=<Board Migrator devices dir>` to also run checks against
real MCXN947 / RT1062 pin data.

**Not yet validated:** a run against a real SDK + board (no SDK/toolchain/probe on the authoring
machine); the west-based SDK scaffold path (marked "assisted"); LinkServer / J-Link / pyOCD
command lines on hardware. Do one pilot POC on a FRDM board before rolling out to the team.

## Notice

Internal FAE productivity tool. Generated firmware must be reviewed, tested and validated by the
FAE; customer packages carry a notice that the POC is not production software. Board Migrator
content (pin data, generator) is used only when installed by the user under its own license; none
of it is redistributed here.
