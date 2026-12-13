# Choose an AI agent

Extract **FPOC-Workbench-0.6.0.zip** and open the folder containing `install.py`. The package includes five skills, portable instructions, the local CLI and the complete Board Migrator source archive. Read the [NXP notice](../NXP-NOTICE.md) before use. Choose an approved client with workspace access. The command line can also run independently.

## Start with one prompt

> Read AGENTS.md in the workspace. Use fpoc-installer to check my machine and show me the setup plan. Reuse my installed tools. After approval, build the FRDM-MCXN947 core 0 UART example with SDK 26.09.00. Check its pins and clocks and leave the board unprogrammed.

| Client | Project instructions | Preview |
| --- | --- | --- |
| GitHub Copilot | [.github/copilot-instructions.md](../.github/copilot-instructions.md) and the shared .agents/skills folders | `python -B install.py --agent copilot` |
| Vero Coder | [AGENTS.md](../AGENTS.md) in project context or the portable export below | `python -B install.py --agent vero` |
| Codex | [AGENTS.md](../AGENTS.md), .agents/skills and .codex/config.toml | `python -B install.py --agent codex` |
| Claude Code | [CLAUDE.md](../CLAUDE.md) routes to the shared workflow | `python -B install.py --agent claude` |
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

## Vero Coder and other clients

The Vero profile uses portable project instructions. A Vero-specific installation path or API has not been verified. If the client supports project rules, attach AGENTS.md or copy its contents into the workspace instructions. When native skill discovery is unavailable, tell the agent to open the referenced SKILL.md files as needed.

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

For `--configure-jlink` the Codex profile uses TOML and the other profiles use the workspace .mcp.json format. Only select this option if your client supports that format. MCUXpresso tools depend on the VS Code extension and host. See [connection details](SETUP.md#board-migrator-mcp-integrations). No custom FPOC MCP server is required.

Do not upload the packaged NXP source, local SDK, schematics, customer firmware or personal credentials to an unapproved service. Keep agent context small by using `fpoc find`, `pin`, `trace`, `cite` and `check` for focused answers.
