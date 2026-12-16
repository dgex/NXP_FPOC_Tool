# Validation record

Local Linux x86-64, SDK manifest v26.09.00, Arm GNU 16.2.0, west 1.5.0, CMake 4.5.1. The local validation installation is a selected subset of the SDK. It contains core, CMSIS, components, MCX and RT device support and selected example sources. Metadata is more extensive than installed applications. Other SDK versions, toolchains, client configurations and Windows hosts need independent validation.

| Target | Local compile and link | Scope |
| --- | --- | --- |
| frdmmcxn947@cm33_core0 | Passed | Console starter and LPUART eDMA seed |
| frdmmcxa156 | Passed | Independent console starter |
| evkbmimxrt1060 | Passed | FlexSPI NOR console starter and independent CRC32 skill exercise |
| evkbmimxrt1170@cm7 | Passed | LCDIFv2 RGB565 seed and RK055MHD091 test card with FlexSPI NOR and SDRAM |

Build results are separate from hardware evidence. Check each project's live status. The CRC32 exercise compiled generated firmware and compared host output for ASCII 123456789 against 0xCBF43926. It exposed precision loss in the report that is covered by a regression test.

## Component selection in 0.7.0

The workbench verifies 463 retained NXP files against a pinned manifest. The inventory covers 375 nonempty device tables, 39 board profiles, 33 Config Tools templates, eight pin and clock scripts, two document parsers, three installer files and three notice or inventory files. Four empty device tables for MCXN546VNL, MCXN547VNL, MCXN946VNL and MCXN947VNL were omitted. Three MCXW72 profiles depend on an unavailable MCXW727CMFTA device table. These lookups fail explicitly.

The remaining sections record earlier validation runs and their original inputs.

## Local NXP checks on 13 December 2026

The registered Board Migrator 1.0.0 ZIP supplied 379 device files and 39 board profiles. Both checked example projects compiled and linked. The FRDM-MCXN947 example checked P1_8 and P1_9, the 150 MHz boot configuration and the 12 MHz Flexcomm 4 console source. The MIMXRT1170-EVKB example checked LPUART1, three panel GPIOs and the 996 MHz M7 root. These frequencies come from static SDK evidence. The RT1170 binary matched the earlier hardware-tested image byte for byte. No board was reprogrammed during these checks.

The 13-page FRDM-MCXN947 schematic 90818-MCXN947SH revision C returned R55 on page 7. Netlist and BOM tests used synthetic data. Physical connectivity and population remain unverified. ChipDocs was left unauthenticated for the local run.

Config Tools 26.12.0.202612081616 ran in a Linux network namespace with no external network. Neither processor model was cached. The tool produced empty processor fields and no usable exports. Both generation attempts failed without publishing a candidate. A separate test exercised the original NXP generation script using a fixture executable that returned SDK files. Successful live generation still needs the corresponding processor and board data.

## Installer validation for Codex 0.5.0

A disposable Linux workspace used the original Board Migrator probes and fetched a fresh SDK v26.09.00 checkout. The six selected SDK repositories used about 2 GiB on this machine. A clean extraction created its own west environment, indexed that checkout and built both checked briefs using an existing Arm GNU toolchain. A separate test registered an existing SDK and repeated setup without another SDK download.

The RT1170 debug image contained absolute SDK filenames in assertion strings. The new SDK path changed image length and offsets. A diagnostic rebuild that mapped the source path back to the pilot SDK path reproduced the original binary byte for byte. The distributed compiler settings were unchanged. Always verify against the locally built image.

The tests cover Windows installer selection and simulated component results, J-Link path discovery, settings preservation and backups, source tampering, and exclusion of personal MCP settings from release packages. Windows system installation, active MCP connections, administrator dialogs and OAuth were not exercised. No board was programmed during installer validation.

## Portable workbench 0.6.0

A clean Linux extraction was tested with an empty home directory, no external Board Migrator archive, a prepared dependency cache, SDK 26.09.00 and Arm GNU 16.2.0. Setup ran with networking disabled. The bundled data returned 379 device records, 39 board profiles and ball A1 for FRDM-MCXN947 P1_8. All 78 tests passed. Both checked applications compiled and the RT1170 binary matched the original hardware-tested image with the same SDK path.

GitHub Copilot CLI 1.0.125 listed all five enabled project skills from the extracted folder. The Vero profile was tested by exporting instructions and five SKILL.md files to temporary paths. Native Vero Coder discovery was not validated. Client profile checks do not establish authenticated sessions or live MCP operation.

## Vero project and global installation 0.6.1

The distribution checks each project copy in .verorules/skills against its shared source. Tests parse all five YAML headers, validate folder names and descriptions, and exercise preview, conflict handling, restoration and repeated installation. The global installation test uses an isolated home directory. These are filesystem and CLI checks. Vero Studio was unavailable for live discovery.

## Repeat checks

```sh
uv run --locked --dev pytest -q
uv run --locked --dev ruff check fpoc tests
uv run --locked --dev ruff format --check fpoc tests
cc -Wall -Wextra -Werror -fsanitize=address,undefined tests/test_card.c -o /tmp/fpoc-card
/tmp/fpoc-card > /tmp/fpoc-preview.ppm
```

The tests exercise the CLI with a temporary SDK fixture, the project MCP configuration, example selection and import, numeric and malformed records, serial simulation, stale evidence, resource collisions, path restrictions, manifest integrity and deterministic packaging. The POSIX pseudoterminal test uses fixture firmware. The C test renders the same RGB565 pattern as the panel firmware. The [preview](display-preview.png) is a host render.

The index recognized 1,812 example.yml files and skipped 221 files without usable board mappings or parseable metadata in the validation checkout. Use `uv run --locked fpoc find frdmmcxn947 "lpuart edma" --limit 1` to reproduce the context-size example. The CLI response was measured with wc -c and compared with examples/driver_examples/lpuart/edma_transfer/example.yml. This is a single query, with no measurement of billed tokens or end-to-end savings.

## PDF lookup and J-Link detection in 0.13.2, 16 December 2026

`fpoc cite` on a PDF no longer needs pdftotext. Without it, the requested pages are read with pypdf in layout mode. An automated test builds a five-page PDF, hides pdftotext and finds the search term on pages 2 and 5. `doctor` now reports SEGGER J-Link only when SEGGER's JLinkGDBServer sits beside the program, after a Windows report showed the Eclipse Adoptium `JLink.EXE` listed as J-Link. The test covers a JDK `JLink` on PATH, two versioned SEGGER folders and a SEGGER installation on PATH. These checks ran on Linux. Detection on a Windows host was not repeated.

## Vero skill format in 0.13.1, 16 December 2026

The five skills were rewritten in the agentskills.io format that Vero Coder expects, after a user reported that Vero could not list them. Each description now says when to use the skill. The skill bodies are ASCII only, have no relative links leading outside the skill folder, and name the other skills and toolkit documents in plain text. The automated suite checks these rules for every project copy in .verorules/skills. The release ZIP was extracted to a new folder. The Vero profile reported all five project skills present and current. A global installation into an isolated home directory wrote five skills with the workspace path and no relative parent links. These are filesystem and CLI checks. Live discovery in Vero Coder was not validated.

## Quality gates and page index in 0.13.0, 15 December 2026

A scratch workspace was created from examples/mcx-checked.json and built with west against SDK 26.09 for frdmmcxn947@cm33_core0. The unchanged seed passed the stub scan, warning gate and registration check. Then a TODO comment, an unused variable and an unregistered C file were added. After a rebuild each gate blocked on its own finding at the right file and line. A deviation record for the warning was listed as pending, approved through `deviations approve`, and then waived by the warning gate. Editing the record afterwards made it unbound. The page index was built over the FRDM-MCXN947 schematic PDF and a Markdown note. Ranked search found a resistor reference on page 7. A citation of page 999 was rejected. The automated suite covers the same paths with fixtures. The plan approval stop is agent guidance and has no automated test.

## J-Link MCP extension in VS Code agents, December 2026

The December 16 Windows report supersedes the earlier Vero assumption. Vero Coder 2.3.8 lacked `jlink` despite a working Klievan 0.8.0 standalone server and native VS Code registration. The 0.14.1 tests simulate Windows Vero registration during dependency setup, opt-out, version selection, extension upgrades, backups and conflicts. A live Vero session still needs to confirm `check_setup`.

## RT1170 hardware run on 13 December 2026

The EVKB M7 and RK055MHD091 test used SDK 26.09.00 with the 64 MB QuadSPI flash algorithm, pyOCD 0.47.0 and MCU-Link CMSIS-DAP. The flash readback matched the 45,764-byte application image. After a physical reset the operator confirmed the visible card and running counter. A live diagnostic recording at 115200 8N1 contained panel_init 1 and vblank counts 120, 240 and 360. Two subsequent reads gave 1560 and 1680. Only the first three counts are in the measurement window. This validates basic display bring-up. It does not establish refresh rate or touch performance.

The raw recording SHA-256 was `36eb0c4bdd4a5a71d4ebe834d762808ceffb7108d3892362a1a151ed347ed34f`. An initial debugger reset did not boot the application. See the [RT1170 procedure](RT1170.md) for recovery. The successful window came from a direct pySerial recording. It was registered locally against the verified build after adding the reset-byte handling. No successful hardware result is preloaded in new projects.

## 0.15.0 probe selection

On Linux, passive USB discovery identified a FRDM-MCXN947 running MCU-Link CMSIS-DAP V3.165 and selected LinkServer. LinkServer was absent, so testing stopped before target access. Automated tests simulate routing, serial selection, board mismatch handling, MCP calls, flash and snapshot commands. Physical programming, readback and debugger attachment remain unverified.
