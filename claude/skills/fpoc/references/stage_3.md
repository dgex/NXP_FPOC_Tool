# Stage 3 - build loop

Activate `fpoc-bringup` (build section). Loop, max 6 iterations (then STOP and report):

1. `S build` (auto-detects armgcc script / CMake preset / west; override once with
   `S config --set build_cmd=... build_cwd=...`). Read only the digest it prints.
2. On `BUILD=fail`: fix the FIRST error first; follow the `HINT` lines (missing driver component,
   wrong API for this SDK version -> grep the header). Open the log only around the first error.
3. On pass: `S lint`. ERROR -> fix. WARN -> fix or note why it is fine (`S assume`).
4. Check `MEM` lines: > 90% of a region is a risk for the demo -> note it.
5. `S stage --set 4`.
