"""Board Migrator probes and FPOC workspace setup. Standard library only at startup."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from . import agents, environment, vero_jlink
from .vendor import Components
from .vero_jlink import jlink_entry

WIN = os.name == "nt"
BIN = "Scripts" if WIN else "bin"
PY = "python.exe" if WIN else "python"
WEST = "west.exe" if WIN else "west"
CHIPDOCS = "https://mcp.gw.ext.nxp.com/mcp"
MANIFEST = "0a103dfa35e7d6ae1eabf516488259fb9b423075"
PROJECTS = (
    "core",
    "CMSIS",
    "mcu-sdk-components",
    "mcux-devices-mcx",
    "mcux-devices-rt",
    "mcu-sdk-examples",
)
PACKAGES = {
    "build": "MCUXpresso SDK Developer",
    "linkserver": "LinkServer",
    "segger": "SEGGER J-Link",
    "config": "MCUXpresso Configuration Tools",
}
EXTENSIONS = {"mcux": "NXPSemiconductors.mcuxpresso", "jlink": "Klievan.jlink-mcp"}


def read_json(path):
    return json.loads(path.read_text("utf8")) if path.is_file() else {}


def source_files():
    components = Components()
    return {
        name: components.read("installer/" + name)
        for name in ("SKILL.md", "scripts/installer.py", "references/install_guide.md")
    }


def run(args, **kwargs):
    return subprocess.run([str(x) for x in args], check=True, **kwargs)


def probe(files):
    """Run unmodified, verified vendor checks. 30 and 31 denote missing dependencies."""
    python = Path(".venv") / BIN / PY
    if not python.is_file():
        python = Path(sys.executable)
    report = {"missing": [], "build": [], "agent": []}
    with tempfile.TemporaryDirectory() as work:
        script = Path(work) / "installer.py"
        script.write_bytes(files["scripts/installer.py"])
        commands = {"probe": 31, "tools": 30, "jlink-settings": 0, "jlink-path": 0}
        for command, missing in commands.items():
            proc = subprocess.run(
                [str(python.absolute()), "-I", "-B", "-X", "utf8", str(script), command],
                cwd=work,
                capture_output=True,
                encoding="utf8",
                timeout=60,
                check=False,
            )
            if proc.returncode not in (0, missing):
                raise ValueError(f"NXP {command} check failed: {proc.stderr[-300:]}")
            for line in proc.stdout.splitlines():
                if line.startswith("MISSING|"):
                    report["missing"].append(line.split("|")[1])
                elif line.startswith("AGENT_CHECK|"):
                    report["agent"].append(line.split("|")[1])
                elif line.startswith("TOOL_") and line.endswith("=missing"):
                    report["build"].append(line[5:].partition("=")[0])
                elif line.startswith("JLINK_FOLDER=") and line.partition("=")[2]:
                    report["segger"] = line.partition("=")[2]
    return report


def program(name):
    return shutil.which(name)


def nxp_installer():
    base = os.getenv("LOCALAPPDATA")
    if base:
        path = Path(base) / "Programs/MCUXpressoInstaller/MCUXpressoInstaller.exe"
        if path.is_file():
            return path
    return None


def windows_plan(report):
    missing = report["missing"]
    actions = []
    if "MCUXpresso for VS Code extension" in missing:
        actions.append("mcux")
    if report["build"] or not program("ninja"):
        actions.append("build")
    if "build" in actions and "mcux" in actions and not program("code") and nxp_installer():
        # SDK Developer also supplies VS Code and its NXP extension.
        actions.remove("mcux")
    if not program("LinkServer") and not any(Path("C:/NXP").glob("LinkServer*/LinkServer.exe")):
        actions.append("linkserver")
    for key, name in (
        ("segger", "SEGGER J-Link"),
        ("config", "NXP Config Tools"),
        ("node", "Node.js"),
        ("jlink", "jlink MCP extension"),
    ):
        if name in missing:
            actions.append(key)
    return actions


def check_dump(data):
    if isinstance(data, dict):
        entries = [data] if "exitCode" in data else []
        children = data.values()
    elif isinstance(data, list):
        entries, children = [], data
    else:
        return []
    return entries + [row for child in children for row in check_dump(child)]


def install_windows(action):
    if not WIN:
        raise ValueError("Windows installers cannot run on this host")
    if action in EXTENSIONS:
        code = program("code")
        if not code:
            raise ValueError("Install VS Code with its code command first")
        extension = EXTENSIONS[action]
        run([code, "--install-extension", extension])
        names = run([code, "--list-extensions"], capture_output=True, text=True).stdout
        if extension.lower() not in names.lower().splitlines():
            raise ValueError(f"Extension not confirmed: {extension}")
        return True
    if action == "node":
        if not program("winget"):
            raise ValueError("Install Node.js LTS from https://nodejs.org/en/download")
        run(["winget", "install", "--id", "OpenJS.NodeJS.LTS", "--exact"])
        return True
    installer = nxp_installer()
    if not installer:
        raise ValueError("MCUXpresso Installer not found. See docs/INSTALL.md")
    env = os.environ.copy()
    env.pop("ELECTRON_RUN_AS_NODE", None)
    with tempfile.TemporaryDirectory() as work:
        dump = Path(work) / "result.json"
        run([installer, "install", "--dump", dump, "-p", PACKAGES[action]], env=env)
        records = check_dump(json.loads(dump.read_text("utf-8-sig")))
        if not records or any(str(r["exitCode"]) != "0" for r in records):
            raise ValueError(f"Installer did not confirm all components of {PACKAGES[action]}")
        return any(r.get("envUpdate") is True for r in records)


def configure_mcp(entry=None):
    """Append missing workspace entries. Preserve all existing settings and comments."""
    path = Path(".codex/config.toml")
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("Refusing linked Codex settings")
    before = path.read_bytes() if path.exists() else b""
    config = tomllib.loads(before.decode("utf8"))
    servers = config.get("mcp_servers", {})
    wanted = {"chipdocs": {"url": CHIPDOCS, "required": False}}
    if entry:
        wanted["jlink"] = entry
    additions = ""
    for name, fields in wanted.items():
        if name in servers:
            if any(servers[name].get(k) != v for k, v in fields.items() if k != "required"):
                raise ValueError(f"Existing {name} settings differ. Review {path} manually")
            continue
        additions += f"\n[mcp_servers.{name}]\n"
        for key, value in fields.items():
            if isinstance(value, dict):
                additions += f"[mcp_servers.{name}.{key}]\n"
                additions += "".join(
                    f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in value.items()
                )
            else:
                additions += f"{key} = {json.dumps(value, ensure_ascii=False)}\n"
    if not additions:
        return
    updated = before + additions.encode("utf8")
    tomllib.loads(updated.decode("utf8"))
    update_settings(path, before, updated)


def update_settings(path, before, updated):
    path.parent.mkdir(exist_ok=True)
    if before:
        Path(".fpoc").mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=".fpoc", prefix="agent-", suffix=".bak", delete=False
        ) as backup:
            backup.write(before)
            print("Settings backup:", backup.name)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(updated)
    Path(tmp.name).replace(path)
    print(f"Updated {path}. Reload your agent. Keep machine paths private.")


def configure_json(entry=None):
    """Update the project MCP JSON used by compatible clients."""
    path = Path(".mcp.json")
    if path.is_symlink():
        raise ValueError("Refusing linked agent settings")
    before = path.read_bytes() if path.exists() else b""
    config = json.loads(before) if before else {}
    if not isinstance(config, dict) or not isinstance(config.get("mcpServers", {}), dict):
        raise ValueError("Invalid .mcp.json structure")  # noqa: TRY004 - file validation
    servers = config.setdefault("mcpServers", {})
    wanted = {"chipdocs": {"type": "http", "url": CHIPDOCS}}
    if entry:
        wanted["jlink"] = {"type": "stdio", **{k: v for k, v in entry.items() if k != "required"}}
    changed = False
    for name, fields in wanted.items():
        if name in servers:
            if not isinstance(servers[name], dict) or any(
                servers[name].get(k) != v for k, v in fields.items()
            ):
                raise ValueError(f"Existing {name} settings differ. Review {path} manually")
        else:
            servers[name] = fields
            changed = True
    if changed:
        update_settings(path, before, (json.dumps(config, indent=2) + "\n").encode("utf8"))


def executable(directory, name):
    return program(name) if not directory else shutil.which(name, path=str(directory))


def sdk_root(sdk):
    return sdk / "mcuxsdk" if (sdk / "mcuxsdk").is_dir() else sdk


def get_sdk_env():
    path = Path(".local/fpoc-west").resolve()
    if path != Path.cwd() / ".local/fpoc-west":
        raise ValueError("Expected a local, unlinked SDK environment")
    python = path / BIN / PY
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        run(["uv", "venv", "--python", sys.executable, path])
    if (
        not (path / "pyvenv.cfg").is_file()
        or not python.is_file()
        or not path.is_relative_to(Path.cwd())
    ):
        raise ValueError("Invalid private SDK environment")
    return python


def fetch_sdk():
    """New checkout only. Partial downloads never replace an engineer's west project."""
    dest = Path(".local/fpoc-sdk").absolute()
    if dest.exists():
        raise ValueError(f"Existing SDK directory left untouched: {dest}")
    python = get_sdk_env()
    run(["uv", "pip", "install", "--python", python, "west==1.5.0"])
    west = python.parent / WEST
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        stage = Path(temp) / "sdk"
        run(
            [
                west,
                "init",
                "-m",
                "https://github.com/nxp-mcuxpresso/mcuxsdk-manifests",
                "--mr",
                "v26.09.00",
                "-o=--depth=1",
                stage,
            ],
            cwd=temp,
        )
        head = run(
            ["git", "rev-parse", "HEAD"], cwd=stage / "manifests", capture_output=True, text=True
        ).stdout.strip()
        if head != MANIFEST:
            raise ValueError("Unexpected v26.09.00 SDK manifest revision")
        run([west, "update", "--narrow", "-o=--depth=1", *PROJECTS], cwd=stage)
        stage.rename(dest)
    return dest


def configure_sdk(sdk, west, arm):
    root = sdk_root(sdk)
    if not (root / "MCUX_VERSION").is_file() or not (root / "examples").is_dir():
        raise ValueError(f"Missing SDK examples or MCUX_VERSION in {root}")
    if not west:
        requirements = root / "scripts/requirements-base.txt"
        if not requirements.is_file():
            raise ValueError(
                "Supply a working --west-bin or an SDK with scripts/requirements-base.txt"
            )
        python = get_sdk_env()
        run(
            ["uv", "pip", "install", "--python", python, "west==1.5.0", "ninja", "-r", requirements]
        )
        west = python.parent
    if not executable(west, "west"):
        raise ValueError(f"No west executable in {west}")
    run([west / WEST, "topdir"], cwd=root)
    os.environ["FPOC_SDK"] = str(sdk)
    os.environ["FPOC_WEST_BIN"] = str(west)
    os.environ["PATH"] = str(west) + os.pathsep + os.environ["PATH"]
    if arm:
        os.environ["ARMGCC_DIR"] = str(arm)
    args = ["uv", "run", "--locked", "fpoc", "configure", "--sdk", sdk, "--west-bin", west]
    if arm:
        args.extend(["--armgcc", arm])
    if os.getenv("FPOC_DOCS"):
        args.extend(["--docs", os.environ["FPOC_DOCS"]])
    run(args)


def directory(value, variable):
    saved = os.getenv(variable)
    if value and saved and value.expanduser().resolve() != Path(saved).expanduser().resolve():
        raise ValueError(
            f"Conflicting {variable} setting. Clear it before specifying a different path"
        )
    if value or saved:
        return Path(value or saved).expanduser().resolve()
    return None


def register_vero(options, *, apply):
    """Keep optional debugger setup independent of build dependencies."""
    try:
        vero_jlink.configure(apply=apply)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        if options.configure_jlink:
            raise
        print(f"  Vero J-Link registration skipped: {exc}. See docs/SETUP.md#jlink.")


def print_plan(report, sdk, west, arm, windows, options):
    print("Board Migrator 1.0.0 checks")
    print("  Build tools missing:", ", ".join(report["build"]) or "none")
    print("  Vendor checks outstanding:", ", ".join(report["missing"]) or "none")
    print("  Client checks pending:", ", ".join(report["agent"] + ["chipdocs sign-in"]))
    print(
        "  SDK:",
        sdk or ("download 26.09.00" if options.fetch_sdk else "missing, use --sdk or --fetch-sdk"),
    )
    print("  west:", west or "create isolated SDK environment when configuring SDK")
    print("  Arm GNU:", arm or "missing")
    print("  uv:", program("uv") or "use or install a workspace-only copy in .local/fpoc-bootstrap")
    if WIN:
        print("  Windows actions available:", ", ".join(windows) or "none")
        print("  MCUXpresso Installer:", nxp_installer() or "not found")
    else:
        print("  NXP system installation is Windows only. See docs/INSTALL.md for downloads.")
    print(
        "  Workspace actions: sync locked dependencies, verify included NXP components, index selected SDK."
    )
    if options.agent == "vero" and (WIN or options.configure_jlink):
        if options.configure_jlink is False:
            print("  Skipping Vero J-Link registration by request.")
        elif options.configure_jlink and set(windows).intersection(("node", "jlink", "segger")):
            print("  Vero will need Node, Klievan and SEGGER. Rerun setup after installation.")
        else:
            print("  Register J-Link in Vero user settings. Skip with --no-configure-jlink.")
            register_vero(options, apply=False)
    elif options.configure_jlink:
        target = ".codex/config.toml" if options.agent == "codex" else ".mcp.json"
        print(f"  Add verified J-Link launch settings to {target} if missing.")
    else:
        print(
            "  Flash and debug: the jlink MCP server is required before any hardware test."
            " Install Node.js 18+, SEGGER J-Link and"
            " the Klievan.jlink-mcp extension. Copilot uses native registration. Windows Vero setup includes registration."
        )


def ensure_uv():
    """Bootstrap only in the workspace, after the installation plan is approved."""
    if program("uv"):
        return
    target = Path(".local/fpoc-bootstrap").absolute()
    if target.resolve() != target:
        raise ValueError("Expected a local bootstrap environment")
    python = target / BIN / PY
    if not target.exists():
        run([sys.executable, "-m", "venv", target])
    if not python.is_file() or not (target / "pyvenv.cfg").is_file():
        raise ValueError("Incomplete private bootstrap environment")
    if not executable(python.parent, "uv"):
        run([python, "-m", "pip", "install", "uv==0.13.15"])
    if not executable(python.parent, "uv"):
        raise ValueError("Could not bootstrap uv. See docs/INSTALL.md")
    os.environ["PATH"] = str(python.parent) + os.pathsep + os.environ["PATH"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--agent", choices=agents.PROFILES, default="generic", help="Workspace client profile"
    )
    parser.add_argument(
        "--agent-only",
        action="store_true",
        help="Check or export skills, or repair Vero with --configure-jlink, without SDK setup",
    )
    destinations = parser.add_mutually_exclusive_group()
    destinations.add_argument(
        "--skills-dir", type=Path, help="Optional external directory to receive the five skills"
    )
    destinations.add_argument(
        "--global-skills",
        action="store_true",
        help="Install Vero skills under the current user's ~/.vero/skills folder",
    )
    parser.add_argument(
        "--instructions-file", type=Path, help="Optional portable Markdown instructions file"
    )
    parser.add_argument(
        "--guide", help="Read verified NXP guidance: skill, rules, 1, 2.1 through 2.8, 3 or 4"
    )
    parser.add_argument(
        "--apply", action="store_true", help="Apply the approved plan, default is read-only"
    )
    parser.add_argument(
        "--windows-tools",
        nargs="+",
        choices=["all", *PACKAGES, *EXTENSIONS, "node"],
        help="Select missing Windows components, or all",
    )
    parser.add_argument(
        "--configure-jlink",
        action=argparse.BooleanOptionalAction,
        help="Register J-Link (default during Windows Vero setup, optional for other clients)",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--sdk", type=Path, help="Trusted existing SDK workspace")
    group.add_argument(
        "--fetch-sdk", action="store_true", help="Fetch MCX and RT SDK subset if absent"
    )
    for option in ("--west-bin", "--armgcc", "--tools"):
        parser.add_argument(option, type=Path)
    parser.add_argument(
        "--auto",
        action="store_true",
        help="Choose missing build dependencies and fetch the SDK only when absent",
    )
    parser.add_argument(
        "--auto-probe",
        action="store_true",
        help="Register automatic USB backend selection as jlink after setup",
    )
    args = parser.parse_args(argv)
    if args.auto_probe and (
        not args.agent_only
        or args.configure_jlink is not None
        or args.agent == "copilot"
        or args.skills_dir
        or args.instructions_file
        or args.global_skills
    ):
        parser.error("Use --agent-only --auto-probe separately. Copilot uses native registration")
    if args.global_skills:
        if args.agent != "vero":
            parser.error("--global-skills requires --agent vero")
        args.skills_dir = Path.home() / ".vero/skills"
    if args.configure_jlink and args.agent == "copilot":
        parser.error("Copilot uses the native J-Link MCP extension registration")
    if args.agent_only and any(
        (
            args.auto,
            args.guide,
            args.windows_tools,
            args.fetch_sdk,
            args.sdk,
            args.west_bin,
            args.armgcc,
            args.tools,
            args.configure_jlink
            and (args.agent != "vero" or args.skills_dir or args.instructions_file),
        )
    ):
        parser.error(
            "Use --agent-only for skill exports or a separate --agent vero --configure-jlink repair"
        )
    print(
        "Includes selected NXP Board Migrator 1.0.0 sources under the NXP license and AI addendum. See NXP-NOTICE.md.",
        file=sys.stderr,
    )
    if args.agent_only:
        if args.auto_probe:
            python = Path.cwd() / ".venv" / BIN / PY
            if not python.is_file():
                raise ValueError("Finish dependency setup before registering automatic probes")
            entry = {"command": str(python), "args": ["-I", "-m", "fpoc.probe_mcp"]}
            if args.agent == "vero":
                vero_jlink.configure(apply=args.apply, auto_entry=entry)
            else:
                path = ".codex/config.toml" if args.agent == "codex" else ".mcp.json"
                print(path, "jlink", json.dumps(entry))
                if args.apply:
                    if args.agent == "codex":
                        configure_mcp({**entry, "required": False})
                    else:
                        configure_json(entry)
                else:
                    print("Preview only. Repeat with --apply after approval.")
            return 0
        if args.configure_jlink:
            vero_jlink.configure(apply=args.apply)
            return 0
        agents.prepare(args.agent, args.skills_dir, args.instructions_file, apply=args.apply)
        return 0
    files = source_files()
    if args.guide:
        if args.guide == "skill":
            print(files["SKILL.md"].decode())
        else:
            guide = files["references/install_guide.md"].decode()
            sections = re.split(r"(?m)^#{2,3} ", guide)
            key = "Rules" if args.guide == "rules" else args.guide
            matches = [s for s in sections if s.split()[0].rstrip(".") == key]
            if len(matches) != 1:
                raise ValueError("Unknown guide section")
            print(matches[0])
        return 0
    agents.prepare(args.agent, args.skills_dir, args.instructions_file)
    if not Path("pyproject.toml").is_file():
        raise ValueError("Run from the FPOC workbench directory")
    if any(Path(d).is_symlink() for d in (".local", ".fpoc", ".venv")):
        raise ValueError("Setup requires local workspace directories")
    if args.windows_tools and not WIN:
        raise ValueError("Windows installations are unavailable on Linux and macOS")
    sdk = directory(args.sdk, "FPOC_SDK")
    west = directory(args.west_bin, "FPOC_WEST_BIN")
    arm = directory(args.armgcc, "ARMGCC_DIR")
    environment.load_paths()
    sdk = sdk or directory(None, "FPOC_SDK")
    west = west or directory(None, "FPOC_WEST_BIN")
    arm = arm or directory(None, "ARMGCC_DIR")
    tools = (
        args.tools
        or os.getenv("MCUX_CONFIG_TOOLS_PATH")
        or read_json(Path(".fpoc/nxp.json")).get("tools")
    )
    if tools:
        tools = Path(tools).expanduser().resolve()
        if not (tools / "bin" / ("tools.exe" if WIN else "tools")).is_file():
            raise ValueError("Expected Config Tools root containing bin/tools or bin/tools.exe")
        os.environ["MCUX_CONFIG_TOOLS_PATH"] = str(tools)
    if not sdk:
        sdk = next(
            (
                p.resolve()
                for p in (Path(".local/fpoc-sdk"), Path(".local/sdk"), Path.home() / "mcuxsdk")
                if (sdk_root(p) / "MCUX_VERSION").is_file()
            ),
            None,
        )
    if args.auto:
        if not sdk:
            args.fetch_sdk = True
        if WIN and not args.windows_tools:
            args.windows_tools = ["build"]
    if args.fetch_sdk and sdk and sdk != Path(".local/fpoc-sdk").resolve():
        raise ValueError(f"SDK already found at {sdk}. Omit --fetch-sdk to keep it")
    if arm:
        os.environ["PATH"] = str(arm / "bin") + os.pathsep + os.environ["PATH"]
        if not executable(arm / "bin", "arm-none-eabi-gcc"):
            raise ValueError("Invalid Arm GNU root, expected bin/arm-none-eabi-gcc")
    elif program("arm-none-eabi-gcc"):
        arm = Path(program("arm-none-eabi-gcc")).parent.parent
    if not west and program("west") and not args.fetch_sdk:
        west = Path(program("west")).parent
    report = probe(files)
    windows = windows_plan(report) if WIN else []
    print_plan(report, sdk, west, arm, windows, args)
    selected = args.windows_tools or []
    actions = [key for key in windows if key in selected or "all" in selected]
    for key in actions:
        print("  Selected:", PACKAGES.get(key) or EXTENSIONS.get(key) or "Node.js LTS")
    if not args.apply:
        print("Preview only. Repeat approved options with --apply to proceed.")
        return 0
    if args.agent in ("vero", "claude") or args.skills_dir or args.instructions_file:
        agents.prepare(args.agent, args.skills_dir, args.instructions_file, apply=True)
    print("  Verified NXP files:", Components().verify_all(), flush=True)
    for action in actions:
        print("Installing", action, flush=True)
        if install_windows(action):
            print(
                "Reload VS Code and restart your shell, then repeat the command to recheck and resume."
            )
            return 2
        report = probe(files)
        if action in windows_plan(report):
            raise ValueError(
                f"{action} still missing after installation. Check the installer and restart your shell"
            )
    if args.agent == "vero" and (args.configure_jlink or (WIN and args.configure_jlink is None)):
        register_vero(args, apply=True)
    ensure_uv()
    run(
        [
            "uv",
            "sync",
            "--locked",
            *([] if Path(".venv").exists() else ["--python", sys.executable]),
        ]
    )
    run(["uv", "run", "--locked", "fpoc", "nxp", *(["--tools", tools] if tools else [])])
    if args.fetch_sdk and not sdk:
        sdk = fetch_sdk()
    if sdk:
        configure_sdk(sdk, west, arm)
    run(["uv", "run", "--locked", "fpoc", "doctor"])
    final = probe(files)
    if args.configure_jlink and args.agent != "vero":
        configure = configure_mcp if args.agent == "codex" else configure_json
        configure(jlink_entry(final))
    elif args.agent == "codex":
        configure_mcp()
    elif args.agent in ("copilot", "claude"):
        configure_json()
    print("Outstanding NXP checks:", ", ".join(final["build"] + final["missing"]) or "none")
    print("Verify MCP availability in the client. ChipDocs sign-in is personal.")
    print(
        "The jlink MCP server is required before any flash, reset or runtime debug."
        " Reload VS Code and ask the agent to run check_setup. See docs/SETUP.md#jlink."
    )
    if (
        not sdk
        or final["build"]
        or not program("ninja")
        and not (west and executable(west, "ninja"))
    ):
        print("Setup incomplete. Check the SDK, compiler, CMake, Ninja and Git.")
        return 2
    run([sys.executable, "run.py", "schema"], stdout=subprocess.DEVNULL)
    print("Build dependencies checked. Next ask your agent: Run nxp-fpoc to start my FPOC.")
    return 0


def entrypoint():
    try:
        raise SystemExit(main())
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Setup stopped: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    entrypoint()
