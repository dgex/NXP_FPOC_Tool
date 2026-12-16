# Install FPOC Workbench

## Stage 1. Install the user skills

1. Open the folder where you want to create projects in VS Code or your coding agent. Review the [NXP notice](NXP-NOTICE.md), agreement and AI addendum before use.
2. Give the agent the path to your ZIP and send this request.

   > Install the skills of the package `<path>/FPOC-Workbench-0.14.1.zip` into my user skills folder. Copy all five folders directly from `skills/`, including scripts and references. Stop before installing dependencies.

3. Restart the editor and reopen the same folder. Check for `nxp-fpoc`, `fpoc-installer`, `fpoc-fit`, `fpoc-firmware` and `fpoc-debug`.
4. Run **`/fpoc-installer`**. Review each proposed installation. If the editor needs to reload, run the installer again afterwards.
5. Run **`/nxp-fpoc Create a project called RT1170-Display`**. Open the returned project folder. Use your client's skill picker or plain skill names if it has no slash commands.

For manual installation, copy the five complete folders into the directory below. Keep them together. The original extraction can then be discarded.

| Client | User skills directory |
| --- | --- |
| GitHub Copilot | `~/.copilot/skills/` |
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.agents/skills/` |
| Vero Coder | `~/.vero/skills/` |

The installed **toolkit** is `nxp-fpoc/scripts/` inside that directory. It contains the shared CLI, examples, installer and Python environment. Keep this path stable. Other clients can use [the client guide](docs/CLIENTS.md).

For a skills-only request, complete steps 1 to 3 only. Use the named release ZIP. Verify its checksum if supplied. Copy each complete folder directly under the client directory without a wrapper. Preserve hidden files and unrelated skills. Skip identical files and stop on conflicts. Check each folder against its SKILL.md name and confirm that nxp-fpoc/scripts/install.py exists. Report file verification and live discovery separately. No Python, SDK, dependency setup or firmware work is needed in this stage.

## Stage 2. Set up dependencies

Follow fpoc-installer from the installed skills. On Windows, approved Vero dependency setup registers J-Link automatically when Node.js, SEGGER and the Klievan extension are available. Reload VS Code and ask Vero to list its jlink tools and run check_setup. Never accept license terms, sign in or access hardware on the user's behalf during setup. See [manual setup](docs/INSTALL.md).

## Stage 3. Start firmware

1. Put schematics under `hardware/board/`, `hardware/display/` and `hardware/extensions/`. Add cable or connector mappings under `hardware/wiring/`. Put local reference manuals, datasheets and errata under `documents/`. The agent can search these local files when ChipDocs is unavailable or lacks the device documentation.
2. In the project chat, ask the skill to start firmware. Include the exact part and revision, the core if known, what is connected and what the demo should do.

   > Use nxp-fpoc to start firmware for this project. Review my local documents, confirm the SDK release and workspace with me, check the wiring, then build the demo. Leave the board unprogrammed.

3. Confirm the SDK release and local workspace when asked, even if setup already detected one. A compatible SDK needs west support. An IDE-only ZIP may be missing the required files. [NXP SDK Builder](https://mcuxpresso.nxp.com/)
4. Review the build plan the agent shows: board, core, SDK, starting example, pins and wiring, behavior and test. Approve it or say what to change. Nothing is generated or built until you approve.
5. After a successful build, look for the ELF under `build/` and the compiler log under `logs/`. The agent reports the build result and any hardware questions still open.
