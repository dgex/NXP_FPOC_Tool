# {{NAME}} - Proof of Concept ({{VERSION}}, {{DATE}})

**Use case:** {{USE_CASE}}
**Board:** {{BOARD}}  |  **MCU:** {{SOC}}  |  **MCUXpresso SDK:** {{SDK_VERSION}}  |  **Started from SDK example:** `{{BASE_EXAMPLE}}`

## What this POC demonstrates

{{FEATURES}}

## How to check it (acceptance criteria)

{{ACCEPTANCE}}

## Wiring

{{WIRING}}

Hardware checks run by FAE tooling are in `docs/hw_check_report.md`. Accepted deviations:

{{WAIVERS}}

## Build and flash

Prebuilt image: `binaries/{{BINARY}}` - build status at packaging: {{BUILD_STATUS}}.

1. Install the MCUXpresso SDK {{SDK_VERSION}} for {{BOARD}} and set the environment variable
   `SdkRootDirPath` to its root folder (the build files reference the SDK through it).
2. Build with the Arm GNU toolchain (set `ARMGCC_DIR`) from `firmware/` - with
   MCUXpresso for VS Code: *Import project*; on the command line: the `armgcc/build_debug.*`
   script or CMake preset in `firmware/`.
3. Flash with MCUXpresso for VS Code, LinkServer or J-Link, open the debug console at 115200 8N1
   (unless stated otherwise in the acceptance criteria), reset the board.

## Not in scope / known limitations

{{OUT_OF_SCOPE}}

{{LIMITATIONS}}

## Process notes

{{PROCESS_GAPS}}

## Important notice

This proof of concept was created quickly to evaluate feasibility on the board above. It is
**not production software**: it has not been through NXP or customer qualification, and error
handling, power management, security and robustness are limited to what the demo needs. Parts of
it were produced with AI assistance and reviewed by an NXP FAE. You must review, test and validate
it before any further use. The software is subject to the license terms of the MCUXpresso SDK
components it contains (see each file header and the SDK license files).
