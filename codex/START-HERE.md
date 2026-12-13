# Start FPOC in three messages

Open the extracted **FPOC-Workbench** folder in your approved coding agent. If your agent can read local ZIP files, you can give it the download path in message 1 and let it extract the package. Use a local agent that can read files and run commands. Read the [NXP notice](NXP-NOTICE.md) before use.

## 1. Install the skills

> Install the FPOC skills from this package for this workspace. Follow START-HERE.md and verify the five skills. Stop before installing dependencies.

## 2. Prepare the computer

> Run fpoc-installer. Check my dependencies, reuse what is installed and install the missing build tools and SDK after I approve the plan. Verify setup.

## 3. Start the proof of concept

> Run nxp-fpoc to start a new FPOC. Ask me which SDK to copy, which board I have and what I want to demonstrate. Check the pins and clocks, build the firmware and leave the board unprogrammed.

You can include your hardware in message 3. For example, ask for an M7 display test on MIMXRT1170-EVKB with RK055MHD091. A host may ask you to reload after installing skills. You handle license, administrator and sign-in prompts. [Installation details](docs/INSTALL.md) · [Agent profiles](docs/CLIENTS.md)

### Choose the SDK for each FPOC

The agent asks which SDK release and workspace to use, even if setup found one. Choose a local workspace or visit [NXP SDK Builder](https://mcuxpresso.nxp.com/). Extract downloads first. IDE-only packages may lack west support. For a compatible checkout use [NXP's west manifests](https://github.com/nxp-mcuxpresso/mcuxsdk-manifests) or ask fpoc-installer for help.

Replace `"PATH"` in CLI examples with the selected west workspace or its mcuxsdk directory. Use the same `--sdk "PATH"` for check and init. The CLI validates the release, board, core and example before creating firmware. Each project gets a separate copy under `output/NAME/sdk/` with mcuxsdk, the manifest directory and .west/config. Git history, virtual environments and Python caches are excluded. Use a workspace without linked SDK entries. Allow disk space for each copy. Keep it local and unchanged.

Builds require this copy. For an older project without one, run `python run.py attach-sdk NAME --sdk "PATH"` and rebuild. To change SDKs, start a new project. For project-specific find and cite commands set FPOC_SDK to the project SDK directory and run `python run.py index` first.

## Instructions for the agent

Complete the requested stage only. Return the next message to paste when ready. Never accept terms or sign in for the user.

**Skills only.** If given the release ZIP, extract it into a new writable folder without replacing existing work. Locate the root containing install.py and AGENTS.md. Keep the whole workbench together. Review NXP-NOTICE.md. Check the five folders fpoc-installer, nxp-fpoc, fpoc-fit, fpoc-firmware and fpoc-debug. Each SKILL.md must contain a matching name and a description. Use the appropriate project directory below.

- Vero Coder scans .verorules/skills/. Codex and GitHub Copilot use .agents/skills/. These are already populated. Leave matching files intact.
- For Claude Code use .claude/skills/. For another client use its documented project skills location if known. Otherwise load AGENTS.md and the relevant shared SKILL.md directly.
- If Python 3.11+ is present, run `python -B install.py --agent PROFILE --agent-only --apply` from the root. Substitute vero, copilot, codex, claude, gemini or generic. For a custom directory add `--skills-dir PATH`. Prefer the client’s own skill list to confirm discovery when available.
- Without Python, verify the files directly and copy missing SKILL.md files from .agents/skills/ into the corresponding project folders for Vero or Claude. Do not overwrite edited files. Do not install tools, change global settings or start firmware work. If the client cannot see the folder, tell the user to open it. Distinguish verified files from live discovery.

**Dependencies.** Load .agents/skills/fpoc-installer/SKILL.md. Run its checks and approved installation. Report remaining requirements or offer message 3.

**Firmware.** Load .agents/skills/nxp-fpoc/SKILL.md and start the requested workflow. If the client has no skill command, read the referenced file directly. Keep hardware operations separate from builds.
