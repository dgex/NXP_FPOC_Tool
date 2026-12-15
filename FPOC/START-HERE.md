# Install FPOC Workbench and create your first project

You need the FPOC Workbench ZIP and a local coding agent with access to your files and a terminal. The agent runs the setup and project commands for you.

## 1. Get the ZIP and open the toolkit

1. Use the supplied `FPOC-Workbench-<version>.zip` or download the named Workbench ZIP from the release assets. GitHub also lists source archives. [FPOC releases](https://github.com/dgex/NXP_FPOC_Tool/releases)
2. Extract the entire ZIP into a writable folder you plan to keep. Preserve hidden folders such as `.agents/` and `.verorules/` so the editor can discover the skills.
3. In your coding agent, open the extracted **FPOC-Workbench** folder containing `AGENTS.md`, `install.py` and `pyproject.toml`. Review the included license and AI addendum before using the toolkit. [NXP notice](NXP-NOTICE.md)

## 2. Set up the workspace skills

Send this message in the toolkit chat.

> Install the five FPOC skills for this workspace. Follow stage 1 of START-HERE.md and stop before installing dependencies.

The agent verifies `nxp-fpoc`, `fpoc-installer`, `fpoc-fit`, `fpoc-firmware` and `fpoc-debug`. Reload the workspace if your client asks. If the chat has no skill picker, use the skill name in plain language and ask the agent to read the skill from the toolkit. [Supported clients](docs/CLIENTS.md)

## 3. Set up the SDK and build tools

Send this message once for the shared toolkit.

> Use fpoc-installer. Check my computer and show me what is already installed, what is missing and what you propose to download. Apply the setup I approve, then verify it.

Review the plan before approving it. The skill can reuse an existing MCUXpresso west workspace and toolchain. If you need an SDK, it can propose downloading the MCX and i.MX RT subset. Tell it if you already have an SDK in another folder. Python 3.11 or newer is required for this stage. If Python or system tools are missing, the agent identifies which ones you need to install. Handle license, administrator and sign-in prompts in your own account. [Installer details](docs/INSTALL.md)

## 4. Create a project

From the toolkit chat, send the following message with your project name.

> $nxp-fpoc Create a new project called RT1170-Display.

The skill creates the folder and returns a link. By default the folder is `Projects/RT1170-Display` beside the toolkit. Include a different parent folder in your message if you want to choose where it goes. Open the returned folder as its own workspace. You should see `PROJECT.md`, `hardware.yaml`, `hardware/` and `documents/`. You can stop here if you only wanted an empty project. [Single-project guide](docs/WORKSPACES.md)

## 5. Add hardware references and start firmware

1. Put schematics under `hardware/board/`, `hardware/display/` and `hardware/extensions/`. Add cable or connector mappings under `hardware/wiring/`. Put local reference manuals, datasheets and errata under `documents/`. The agent can search these local files when ChipDocs is unavailable or lacks the device documentation.
2. In the project chat, ask the skill to start firmware. Include the exact part and revision, the core if known, what is connected and what the demo should do.

   > Use nxp-fpoc to start firmware for this project. Review my local documents, confirm the SDK release and workspace with me, check the wiring, then build the demo. Leave the board unprogrammed.

3. Confirm the SDK release and local workspace when asked, even if setup already detected one. A compatible SDK needs west support. An IDE-only ZIP may be missing the required files. [NXP SDK Builder](https://mcuxpresso.nxp.com/)
4. Review the build plan the agent shows: board, core, SDK, starting example, pins and wiring, behavior and test. Approve it or say what to change. Nothing is generated or built until you approve.
5. After a successful build, look for the ELF under `build/` and the compiler log under `logs/`. The agent reports the build result and any hardware questions still open.

## Instructions for the agent

Complete the requested stage only. Return the next message to paste when ready. Never accept terms or sign in for the user.

**Skills only.** If given the release ZIP, extract it into a new writable folder without replacing existing work. Locate the root containing install.py and AGENTS.md. Keep the whole workbench together. Review NXP-NOTICE.md. Check the five folders fpoc-installer, nxp-fpoc, fpoc-fit, fpoc-firmware and fpoc-debug. Each SKILL.md must contain a matching name and a description. Use the appropriate project directory below.

- Vero Coder scans .verorules/skills/. Codex and GitHub Copilot use .agents/skills/. These are already populated. Leave matching files intact.
- For Claude Code use .claude/skills/. For another client use its documented project skills location if known. Otherwise load AGENTS.md and the relevant shared SKILL.md directly.
- If Python 3.11+ is present, run `python -B install.py --agent PROFILE --agent-only --apply` from the root. Substitute vero, copilot, codex, claude, gemini or generic. For a custom directory add `--skills-dir PATH`. Prefer the client’s own skill list to confirm discovery when available.
- Without Python, verify the files directly and copy missing SKILL.md files from .agents/skills/ into the corresponding project folders for Vero or Claude. Do not overwrite edited files. Do not install tools, change global settings or start firmware work. If the client cannot see the folder, tell the user to open it. Distinguish verified files from live discovery.

**Dependencies.** Load .agents/skills/fpoc-installer/SKILL.md. Run its checks and approved installation. Report remaining requirements or offer message 3.

**Firmware.** Load .agents/skills/nxp-fpoc/SKILL.md and start the requested workflow. If the client has no skill command, read the referenced file directly. Keep hardware operations separate from builds.
