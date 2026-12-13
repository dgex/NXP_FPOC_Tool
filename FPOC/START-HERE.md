# Start FPOC in three messages

Open the extracted **FPOC-Workbench** folder in your approved coding agent. If your agent can read local ZIP files, you can give it the download path in message 1 and let it extract the package. Use a local agent that can read files and run commands. Read the [NXP notice](NXP-NOTICE.md) before use.

## 1. Install the skills

> Install the FPOC skills from this package for this workspace. Follow START-HERE.md and verify the five skills. Stop before installing dependencies.

## 2. Prepare the computer

> Run fpoc-installer. Check my dependencies, reuse what is installed and install the missing build tools and SDK after I approve the plan. Verify setup.

## 3. Start the proof of concept

> $nxp-fpoc Create a new project called RT1170-Display.

The skill creates and verifies the workspace and returns a folder link. Open it and drop schematics into `hardware/` and manuals into `documents/`. To continue, ask the skill to review the hardware and start firmware. It will confirm the SDK and run the checks and build for you. [Single-project guide](docs/WORKSPACES.md)

You can include your hardware in message 3. For example, ask for an M7 display test on MIMXRT1170-EVKB with RK055MHD091. A host may ask you to reload after installing skills. You handle license, administrator and sign-in prompts. [Installation details](docs/INSTALL.md) · [Agent profiles](docs/CLIENTS.md)

### Choose the SDK for each FPOC

The agent asks which SDK release and workspace to use, even if setup found one. Choose a local workspace or visit [NXP SDK Builder](https://mcuxpresso.nxp.com/). Extract downloads first. IDE-only packages may lack west support. For a compatible checkout use [NXP's west manifests](https://github.com/nxp-mcuxpresso/mcuxsdk-manifests) or ask fpoc-installer for help.

Replace `"PATH"` in CLI examples with the selected west workspace or its mcuxsdk directory. Use the same `--sdk "PATH"` for check and init. The CLI validates the release, board, core and example before creating firmware. New projects share the selected read-only SDK. Each project records its absolute SDK path, release, west manifest digest and attachment ID in `sdk.json`. Keep the SDK accessible. The named commands and `output/NAME/` paths below apply to the legacy toolkit layout.

Existing projects with `output/NAME/sdk/` continue using that snapshot. For a project with neither attachment, run `python run.py attach-sdk NAME --sdk "PATH"`. To reconnect a moved shared workspace or accept a reviewed manifest change, add `--replace` and rebuild. Reattachment invalidates prior builds and bench evidence. Use a new project for a different release. FPOC verifies the SDK release, West metadata and recorded board files. If a driver or other dependency changes in place under the same release, rebuild affected projects and repeat any required bench checks.

Run `python run.py index --project NAME` before discovery, then add `--project NAME` to `find` and `cite sdk` to use the same SDK as the build. Refresh the index when switching SDKs.

## Instructions for the agent

Complete the requested stage only. Return the next message to paste when ready. Never accept terms or sign in for the user.

**Skills only.** If given the release ZIP, extract it into a new writable folder without replacing existing work. Locate the root containing install.py and AGENTS.md. Keep the whole workbench together. Review NXP-NOTICE.md. Check the five folders fpoc-installer, nxp-fpoc, fpoc-fit, fpoc-firmware and fpoc-debug. Each SKILL.md must contain a matching name and a description. Use the appropriate project directory below.

- Vero Coder scans .verorules/skills/. Codex and GitHub Copilot use .agents/skills/. These are already populated. Leave matching files intact.
- For Claude Code use .claude/skills/. For another client use its documented project skills location if known. Otherwise load AGENTS.md and the relevant shared SKILL.md directly.
- If Python 3.11+ is present, run `python -B install.py --agent PROFILE --agent-only --apply` from the root. Substitute vero, copilot, codex, claude, gemini or generic. For a custom directory add `--skills-dir PATH`. Prefer the client’s own skill list to confirm discovery when available.
- Without Python, verify the files directly and copy missing SKILL.md files from .agents/skills/ into the corresponding project folders for Vero or Claude. Do not overwrite edited files. Do not install tools, change global settings or start firmware work. If the client cannot see the folder, tell the user to open it. Distinguish verified files from live discovery.

**Dependencies.** Load .agents/skills/fpoc-installer/SKILL.md. Run its checks and approved installation. Report remaining requirements or offer message 3.

**Firmware.** Load .agents/skills/nxp-fpoc/SKILL.md and start the requested workflow. If the client has no skill command, read the referenced file directly. Keep hardware operations separate from builds.
