---
name: fpoc-installer
description: Check dependencies, install missing tools and prepare the FPOC workspace using NXP's board-migrator-installer. Use for first installation, missing SDK, toolchain or MCP setup, and checking an FAE machine before development.
---

Run dependency setup only, from the root containing install.py. Run the commands for the FAE. A request to install skills alone belongs to [stage 1](../../../START-HERE.md), which needs no Python.

1. Review NXP-NOTICE.md. Locate Python 3.11+ with python, python3 or the Windows py launcher. Use the detected interpreter in every command. If absent, explain the approved Python installation step and resume after it is available. Do not install Python or accept licenses for the FAE.
2. Run `python -B install.py --auto --agent PROFILE` without --apply. Use vero, copilot, codex, claude, gemini or generic according to the host. Read the original NXP installer rules with `python -B install.py --guide rules` and only the relevant sections via --guide 2.1 through 2.8. Follow the [installer guide](../../../docs/INSTALL.md).
3. Reuse the detected SDK, west environment and compiler. If an existing SDK is elsewhere use --sdk PATH. Auto mode proposes the SDK subset when missing (about 2 GiB), a private uv if missing and missing Windows build tools. On Linux and macOS system packages remain diagnostic only. Separate optional Config Tools, VS Code and probe integrations from build requirements. Check client MCP availability only where authorized. Never contact hardware in setup.
4. Show one concise plan including downloads, locations and required manual actions. After approval run the same selection with --apply. Install optional Windows components only when requested using --windows-tools with the selected names including build when needed. If a reload is required, explain it and recheck after restart. Do not retry failed system installs without approval.
5. Verify `python run.py doctor` and `python run.py nxp`. Confirm the SDK, west, Git, CMake, Ninja and Arm compiler and report any unresolved items. When ready, stop and offer the prompt “Run nxp-fpoc to start my FPOC.” Do not create a project or access a probe in this stage.
