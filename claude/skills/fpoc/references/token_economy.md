# Token economy - how FPOC Forge stays cheap

Measured habits that cut most of the spend in agent-driven embedded work:

| Instead of | Do | Why |
|---|---|---|
| Re-reading files / replaying chat to resume | `S status` | 15 lines carry stage, gates, decisions, next step |
| `ls -R`, `find`, opening SDK folders | `S sdk find "<words>"`, `S sdk show <ex>`, `S sdk drivers <ip>`, `S sdk proven <pin or ip>` | the SDK is indexed once; a query prints < 10 lines |
| Reading a whole `fsl_xxx.h` (1-3k lines) | `grep -n "status_t LPI2C_MasterInit\|LPI2C_MasterTransferBlocking" fsl_lpi2c.h` then read 15 lines around | you need 2 signatures, not the file |
| Reading a whole example | read only its main .c (`S sdk show` lists files); skip board.c/clock_config.c unless changing them | most of an example is boilerplate you keep as-is |
| Pasting build output | `S build` (prints digest: unique errors, hints, memory) | raw ARM GCC logs are thousands of lines |
| Opening the full log to debug | `grep -n -m3 "error" fpoc/logs/build_NNN.log` and read +-15 lines | |
| Reading a 2000-page reference manual | search first (`pdftotext -f A -l B`, `grep -n`), read the 1-3 pages that hold the fact; with Board Migrator installed use its `bm.py inputs search/page` index | cite the page you used |
| Loading every reference file | only `references/stage_N.md` for the current stage + one recipe | |
| Re-asking the FAE | `S find --topic <t>` first | decisions are persisted |
| Iterating on hardware blindly | `S fault --cfsr ...` and `S serial --expect` give a verdict in a few lines | |
| Long narration | act; persist results to files; report in short lines | |

Model tiering (if the host supports subagents): delegate bounded lookups (datasheet search, finding
an API in the SDK) to a smaller/faster model with a precise question and a required output format;
keep decisions, the HW gate and code authoring in the main agent.

Budgets (defaults, change with `S config --set`): build loop 6 iterations, bench loop 5 iterations
or 30 min, then STOP and report to the FAE with the digest and your best hypothesis.
