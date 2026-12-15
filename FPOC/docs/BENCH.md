# Bench and handoff

## The brief is the contract

Copy a suitable JSON file from examples to briefs, give it a unique lowercase name and use `uv run --locked fpoc init briefs/NAME.json --sdk "PATH"`. Use `fpoc schema` for fields. Edit output/NAME/brief.json after creation. The seed and profile select starting files during init only. To change the starter use a new project name. A target is one physical board, identified within the project by its role.

Default firmware inherits the SDK hello_world board port and emits one boot_ROLE record. An optional seed can be a driver_examples subdirectory with one C file, a recognized mcux_add_source stanza and a BSD-3-Clause source header. The importer preserves the SDK board port and adapts the local CMake source path. More complex dependencies need manual integration. Build and inspect before hardware use.

Write one measurement per line. The parser rejects duplicate keys, unknown IDs, extra fields, wrong units and nonfinite numbers. Blank lines are ignored. Every declared ID needs at least the stated sample count and every value must meet inclusive limits. This is a count and bounds check. Define the statistic, test window, negative controls and source of truth yourself.

```json
{"check":"latency_p99","unit":"us","value":217}
```

To demonstrate a timing claim, define the timestamp points and sample set in the procedure. Validate data integrity and timeout counts separately. Record clock source and rollover handling. Report the exact workload, framing and transfer mode. A benchmark with handshakes between bursts cannot establish continuous streaming throughput.

## Bench procedure

1. Record actual board revision and resource review in the generated brief. Include schematic references and check console ownership. Rebuild. Match the ELF hashes in build/build.json. Use one operator per project and close conflicting serial terminals.
2. Identify the probe, power, boot mode, flash algorithm and board/core. With authorization, the agent programs each image through the `jlink` MCP server, its only path to the board. Verify flash and confirm the correct VCOM with `uv run --locked fpoc ports`.
3. After verifying the images, run the relevant capture command with the actual port and operator alias. Reset or trigger after the port opens. Opening a serial port can affect DTR/RTS. The passive command does not transmit test data.

```sh
uv run --locked fpoc capture rt-boot --port PORT --operator ALIAS --seconds 15 --confirm-flashed
uv run --locked fpoc capture rt1170-display --port PORT --operator ALIAS --seconds 12 --confirm-flashed
```

The eDMA test is an active exception. Use it only on the SDK eDMA echo image. Wait for the command to open VCOM, then reset. The host waits for the matching SDK greeting, sends FPOC0000 through FPOC0009, checks each eight-byte response with a 100 ms read timeout and counts mismatches. The private record retains hex pairs. The seconds option bounds the greeting wait.

```sh
uv run --locked fpoc capture mcx-edma --port PORT --operator ALIAS --confirm-flashed --send-echo8
```

A new capture invalidates the previous active record before opening the port. Keep historical files for diagnosis. A serial window is limited to 8 MiB. A changed brief, firmware tree, image or evidence file invalidates matching results. This is a local consistency check. Board identity, flashed content, active stimulus and authorizations depend on the operator. A simulation, loopback or replay cannot establish physical performance.

## Local handoff

Complete DEMO.md. Check the report against the raw capture and demonstrate reproducibility. Inspect debug information for personal paths, review notices and redistribution rights, and check every included file. Keep internal notes and private logs outside firmware. Avoid edits during capture and packaging.

```sh
uv run --locked fpoc status NAME
uv run --locked fpoc pack NAME --reviewed
```

The ZIP contains brief.json, DEMO.md, REPORT.md, accepted firmware sources, current ELF files, build/build.json and MANIFEST.sha256. Check the printed ZIP digest and run `sha256sum -c MANIFEST.sha256` inside a fresh extraction. An existing archive remains a historical snapshot after changes. Always regenerate before delivery. The command creates a local artifact only.

Use `pack NAME --reviewed --source-only` to leave debug ELFs on the bench machine. The resulting -source.zip retains hashes for the tested images. A fresh build may differ due to the working directory or toolchain. Verify new artifacts before claiming they are the tested binaries.
