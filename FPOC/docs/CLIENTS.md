# Choose an AI agent

Extract **FPOC-Workbench-0.13.0.zip** and open the folder containing `install.py`. The package includes five skills, portable instructions, the local CLI and selected NXP components. Read the [NXP notice](../NXP-NOTICE.md) before use. Choose an approved client with workspace access. The command line can also run independently.

Use [the three prompts](../START-HERE.md) in order. The first verifies or installs only workspace skills. The second runs fpoc-installer. The third starts nxp-fpoc. If your host does not recognize a skill name, ask it to read the corresponding SKILL.md file directly.

| Client | Project instructions | Preview |
| --- | --- | --- |
| GitHub Copilot | [.github/copilot-instructions.md](../.github/copilot-instructions.md) and the shared .agents/skills folders | `python -B install.py --agent copilot` |
| Vero Coder | [Project skills](../.verorules/skills/) or [global installation](#vero-coder) | `python -B install.py --agent vero` |
| Codex | [AGENTS.md](../AGENTS.md), .agents/skills and .codex/config.toml | `python -B install.py --agent codex` |
| Claude Code | [CLAUDE.md](../CLAUDE.md) routes to the shared workflow. Skills install into .claude/skills/ | `python -B install.py --agent claude --agent-only` |
| Gemini CLI | [GEMINI.md](../GEMINI.md) routes to the shared workflow | `python -B install.py --agent gemini` |
| Other coding assistants | Attach AGENTS.md and give the agent access to this folder and a terminal | `python -B install.py --agent generic` |

The workspace already contains the project files. A profile identifies the instructions to use and selects a compatible MCP format when requested. It does not install the AI client or guarantee a particular client reads a file automatically. A chat-only assistant can suggest commands. Someone with terminal access must execute and verify them.

Add `--apply` after reviewing the plan. Supply `--sdk PATH` to reuse a trusted west workspace or `--fetch-sdk` to download the MCX/RT SDK subset. See [installer options](INSTALL.md). The CLI, board verification, source tree and build outputs are identical across clients.

## GitHub Copilot

[GitHub documents project skills](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills) under `.agents/skills/`. The package also contains [repository instructions](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions?tool=vscode). In VS Code use a trusted local workspace and a mode that supports tools. If Copilot CLI is installed, run the following from the extracted folder.

```sh
copilot skill list --json
```

Look for fpoc-installer, nxp-fpoc, fpoc-fit, fpoc-firmware and fpoc-debug. A remote agent does not automatically have the SDK or USB probe on your local machine.

## Vero Coder

**Project setup is included.** Open the extracted FPOC-Workbench directory itself in Vero Studio. If you cloned the repository, open the FPOC/ directory as your workspace. The skills are stored in `.verorules/skills/<skill-name>/SKILL.md`. Each file starts with YAML metadata whose name matches its folder. Opening the parent directory can prevent project discovery.

Verify or restore missing project files without changing the SDK or installing software.

```sh
python -B install.py --agent vero --agent-only --apply
```

Ask Vero Coder to list its available FPOC skills. Look for `fpoc-installer`, `nxp-fpoc`, `fpoc-fit`, `fpoc-firmware` and `fpoc-debug`. The command checks the files on disk. Only the running client can confirm discovery. Start with this prompt.

> Use fpoc-installer to check this workstation, then use nxp-fpoc for a FRDM-MCXN947 core 0 UART echo. Check the console pins and clock source. Do not connect to a board.

**Optional global installation** makes the skills available to other Vero workspaces. It uses the signed-in user's home directory. On Windows the destination is `%USERPROFILE%\.vero\skills`. On Linux and macOS it is `~/.vero/skills`. Run the first command to preview the five files, then the second to create them.

```sh
python -B install.py --agent vero --agent-only --global-skills
python -B install.py --agent vero --agent-only --global-skills --apply
```

Global skills refer back to this workbench by absolute path. Keep it in a permanent, approved location and reopen Vero after installation. Existing files with different content are left untouched. If a global skill already exists, review it before replacing anything. The standard setup uses project skills only.

The Vero paths follow the client-provided skill specification. This integration does not depend on automatic loading of `.verorules/*.md` files. If skills are unavailable, use [AGENTS.md](../AGENTS.md) as explicit project context.

## Other clients and portable exports

For a single instruction file that also identifies the absolute workbench path, export it to a destination of your choice. This needs Python only and works without a firmware SDK.

```sh
python -B install.py --agent vero --agent-only --instructions-file ".fpoc/vero-instructions.md" --apply
```

If the client supports a custom skills folder, point it directly to `.agents/skills/` or export the five SKILL.md files into its selected directory.

```sh
python -B install.py --agent generic --agent-only --skills-dir "/path/to/client/skills"
python -B install.py --agent generic --agent-only --skills-dir "/path/to/client/skills" --apply
```

These examples use the workbench as the base for relative paths. Keep it in place after export. External instructions refer back to this directory. Identical files are skipped. Conflicting files stop the export without replacement. To update or move an export, choose a fresh directory. Avoid global installation if the agent should only receive these skills for FPOC tasks.

## MCP connections and privacy

The package includes the shared ChipDocs endpoint in .mcp.json for compatible clients and .codex/config.toml for Codex. See [VS Code's MCP configuration guide](https://code.visualstudio.com/docs/agent-customization/migrate-customizations) for client differences. Follow your host's sign-in workflow. Where project MCP settings are unsupported, configure the endpoint using approved client settings or keep the workflow local.

Vero Coder and GitHub Copilot in VS Code get the `jlink` server from the J-Link MCP extension and need no `--configure-jlink`. See the [J-Link setup](SETUP.md#jlink). For agents outside VS Code, `--configure-jlink` writes TOML for the Codex profile and the workspace .mcp.json format for the other profiles. Only select it if your client supports that format. MCUXpresso tools depend on the VS Code extension and host. See [connection details](SETUP.md#board-migrator-mcp-integrations). No custom FPOC MCP server is required.

Do not upload the packaged NXP source, local SDK, schematics, customer firmware or personal credentials to an unapproved service. Keep agent context small by using `fpoc find`, `pin`, `trace`, `cite` and `check` for focused answers.
