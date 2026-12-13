# FPOC Workbench

For requests to install the package skills, follow START-HERE.md stage 1 only. Use fpoc-installer for dependencies and nxp-fpoc for starting firmware.

For a new MCX or i.MX RT project, use the nxp-fpoc skill to create and verify the folder. Handle all terminal steps for the user. See docs/WORKSPACES.md. Use this toolkit root for setup and legacy projects. Run the same commands in any terminal-capable agent. The local CLI does not require an AI service.

- For setup or missing dependencies, read `.agents/skills/fpoc-installer/SKILL.md`. Preview with `python -B install.py`. Selected NXP components are bundled under `vendor/`. Read `NXP-NOTICE.md` and respect the user's installation and license decisions.
- To start or resume firmware, read `.agents/skills/nxp-fpoc/SKILL.md`. Always ask which SDK release and workspace to use or retain, show [NXP SDK Builder](https://mcuxpresso.nxp.com/) and wait for the choice. Pass the confirmed path to `init --sdk PATH` and use the read-only workspace in sdk.json thereafter. For legacy projects use output/NAME/sdk.json. Existing snapshots in output/NAME/sdk remain supported. Only legacy projects require --project NAME for index, find and cite sdk. Ask for missing board, core, panel or wiring facts that affect the design. Use `python run.py doctor` once.
- For board and clock decisions use `.agents/skills/fpoc-fit/SKILL.md`. Check the exact variant, package and board revision. Resolve blocked checks before building. Physical wiring and clock measurements require independent confirmation.
- For implementation read `.agents/skills/fpoc-firmware/SKILL.md`. Keep project work in the active project root (legacy `output/NAME/`). For failures use `.agents/skills/fpoc-debug/SKILL.md`. Keep full logs on disk.
- Load each skill only when needed. Use `chipdocs`, `mcuxpresso-tools` or `jlink` only if the host exposes it and use is authorized. Keep proprietary files local. Do not send code or customer data to documentation services. Never connect to, reset or flash a board without hardware authorization.

If execution is unavailable, request terminal access and report unverified checks. Return the firmware path, checks performed and outstanding hardware assumptions.
