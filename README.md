# NXP FPOC Tool

Fast proof-of-concept firmware for field application engineers working with MCX and i.MX RT MCUs. Start from a matching MCUXpresso SDK example, check board assumptions, then adapt and build locally.

## Choose your workspace

| Edition | Getting started |
| --- | --- |
| **Codex** | [Download the standalone ZIP](https://github.com/dgex/NXP_FPOC_Tool/releases/download/codex-v0.5.0/FPOC-Codex-0.5.0.zip) · [Architecture and tutorial](codex/README.md) · [Release and checksum](https://github.com/dgex/NXP_FPOC_Tool/releases/tag/codex-v0.5.0) |
| **Claude** | [FPOC Forge: overview, install and use](claude/README.md) · [Architecture](claude/docs/ARCHITECTURE.md) · install with `python claude/install.py` (Claude Code) or `--copilot` |

Sign in to GitHub with an account that has repository access. Extract the ZIP and open **`codex/`** as the workspace. If you cloned this repository, open the same subfolder directly. Keep each edition's agent settings and project files in its own directory.

With [uv](https://docs.astral.sh/uv/getting-started/installation/) available, run the following inside `codex/` to test the Codex CLI and workspace configuration without an SDK or a board.

```sh
uv sync --locked
uv run --locked pytest -q tests/test_cli.py
```

For guided setup, use **`$fpoc-installer`** in Codex or [preview the Board Migrator installer workflow](codex/docs/INSTALL.md) with `python -B -m fpoc.installer`. Follow the [first firmware build](codex/README.md#build-your-first-firmware) for a complete UART example.

This independent workbench uses each engineer's own SDK and optional NXP tools. Keep licensed downloads, customer material, credentials and build outputs out of this repository.
