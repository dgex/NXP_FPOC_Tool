"""Build trusted firmware through west without flashing hardware."""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import nxp, workspace
from .board import inspect_target, port_file, sdk_version
from .catalog import sdk_root
from .project import digest, fingerprint, inside, load_json, save
from .sdk import project_sdk


def runner_settings(dest):
    """Keep only device and core identifiers from the disposable SDK build."""
    import yaml

    path = dest / "runners.yaml"
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text("utf8"))
    except (yaml.YAMLError, UnicodeError):
        return {}
    args = data.get("args") if isinstance(data, dict) else None
    result = {}
    for runner in ("jlink", "linkserver"):
        values = args.get(runner) if isinstance(args, dict) else None
        if not isinstance(values, list):
            continue
        for key in ("device", "core"):
            prefix = "--" + key + "="
            choices = [
                arg[len(prefix) :]
                for arg in values
                if isinstance(arg, str) and arg.startswith(prefix)
            ]
            if len(choices) == 1 and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:+-]*", choices[0]):
                result.setdefault(runner, {})[key] = choices[0]
    return result


def compiled_ports(dest, sdk, t):
    """Use CMake's actual source list, independent of log truncation or verbosity."""
    db = inside(dest, "compile_commands.json")
    ports = {}
    board = t.board.split("@")[0]
    if db.is_file():
        for item in load_json(db):
            path = (Path(item["directory"]) / item["file"]).resolve()
            if path.name not in {
                "pin_mux.c",
                "clock_config.c",
                "hardware_init.c",
            } or not path.is_relative_to(sdk):
                continue
            rel = path.relative_to(sdk)
            if rel.parts[:2] == ("examples", "_boards"):
                if rel.parts[2] != board:
                    raise ValueError(f"Unexpected board source {rel}")
                ports[rel.as_posix()] = digest(path.read_bytes())
    if t.seed_pins:
        pins = port_file(sdk, t, "pin_mux.c")
        if not pins or pins.relative_to(sdk).as_posix() not in ports:
            raise ValueError(f"{t.role} build did not confirm the asserted SDK pin_mux.c")
    if t.nxp and t.nxp.clocks:
        ref = inspect_target(sdk, t)
        if ref["errors"] or ref["nxp"].get("clock_source") not in ports:
            raise ValueError("Clock checks do not match compiled SDK source")
        init = port_file(sdk, t, "hardware_init.c")
        if not init or init.relative_to(sdk).as_posix() not in ports:
            raise ValueError("Unconfirmed compiled hardware_init.c")
    return ports


def checked_headers(sdk, t, ports):
    """Track headers used by static checks separately from compiled C sources."""
    board = t.board.partition("@")[0]
    headers = [inside(sdk, f"examples/_boards/{board}/board.h"), port_file(sdk, t, "app.h")]
    headers.extend(
        inside(sdk, Path(rel).with_suffix(".h").as_posix())
        for rel in ports
        if rel.endswith("clock_config.c")
    )
    return {
        h.relative_to(sdk).as_posix(): digest(h.read_bytes()) for h in headers if h and h.is_file()
    }


def jlink_version(folder):
    """Sort key of a JLink_V<digits> folder (V1012 is newer than V798)."""
    match = re.search(r"JLink_V(\d+)", folder.name, re.IGNORECASE)
    return int(match.group(1)) if match else -1


def segger_bases():
    return [
        b
        for b in (
            os.getenv("ProgramFiles"),
            os.getenv("ProgramFiles(x86)"),
            "/opt",
            "/Applications",
        )
        if b
    ]


def segger_jlink():
    """SEGGER J-Link Commander from PATH or the usual SEGGER folders.

    Windows names match without case, so the JDK linker jlink.exe also answers to JLink.
    Only a program beside SEGGER's JLinkGDBServer counts.
    """
    folders = [f for f in os.getenv("PATH", "").split(os.pathsep) if f]
    installs = [f for base in segger_bases() for f in Path(base, "SEGGER").glob("JLink*")]
    folders += [str(f) for f in sorted(installs, key=jlink_version, reverse=True)]
    for folder in folders:
        for name in ("JLink", "JLinkExe"):
            found = shutil.which(name, path=folder)
            if found and any(Path(found).resolve().parent.glob("JLinkGDBServer*")):
                return found
    return None


def doctor():
    tools = {
        k: shutil.which(k)
        for k in (
            "west",
            "arm-none-eabi-gcc",
            "cmake",
            "ninja",
            "git",
            "pdftotext",
            "LinkServer",
        )
    }
    tools["JLink"] = segger_jlink()
    try:
        sdk = sdk_root()
        version = sdk_version(sdk)
    except (ValueError, OSError, KeyError) as error:
        version = str(error)
    try:
        data = nxp.setup()
        vendor = {
            "devices": data["devices"],
            "boards": data["configagent_boards"],
            "missing_default_devices": data["missing_default_devices"],
            "config_tools": data["config_tools"].get("version")
            or data["config_tools"].get("executable")
            or "unavailable",
        }
    except (ValueError, OSError) as exc:
        vendor = {"error": str(exc)[:200]}
    return {
        "sdk": version,
        "sdk_path": os.getenv("FPOC_SDK"),
        "ARMGCC_DIR": os.getenv("ARMGCC_DIR"),
        "tools": tools,
        "nxp": vendor,
    }


def west_args(target, source, dest):
    board, _, core = target.board.partition("@")
    return [
        "west",
        "build",
        "-b",
        board,
        str(source),
        "--toolchain",
        "armgcc",
        "--config",
        target.config,
        *(["-Dcore_id=" + core] if core else []),
        "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
        "-d",
        str(dest),
    ]


def build(root, brief):
    sdk = project_sdk(root)
    version = sdk_version(sdk)
    if version != brief.sdk:
        raise ValueError(f"Brief requires SDK {brief.sdk}, found {version}")
    for t in brief.targets:
        port = inspect_target(sdk, t)
        if port["errors"]:
            raise ValueError(f"{t.role} board check failed: " + " | ".join(port["errors"]))
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["FPOC_SDK"] = str(sdk.parent)
    env["SdkRootDirPath"] = str(sdk)
    west = shutil.which("west")
    if not west:
        raise ValueError("Activate the SDK Python environment containing west")
    # Prefer the SDK's Python over the workbench's virtual environment during configure.
    env["PATH"] = str(Path(west).parent) + os.pathsep + env["PATH"]
    env.pop("VIRTUAL_ENV", None)
    gcc = subprocess.check_output(["arm-none-eabi-gcc", "--version"], text=True, env=env)
    record = {
        "inputs": fingerprint(root),
        "sdk": version,
        "compiler": gcc.splitlines()[0],
        "images": {},
        "runners": {},
        "ports": {},
        "headers": {},
        "memory": {},
    }
    out = inside(root, "build")
    out.mkdir(exist_ok=True)
    logs = inside(root, "logs") if (root / workspace.MARKER).is_file() else out
    logs.mkdir(exist_ok=True)
    inside(out, "build.json").unlink(missing_ok=True)
    for target in brief.targets:
        role = target.role
        with tempfile.TemporaryDirectory(dir=out.resolve()) as tmp:
            dest = Path(tmp) / "app"
            args = west_args(target, (root / "firmware" / role).resolve(), dest)
            log = inside(logs, role + ".log")
            commands = inside(out, role + ".compile_commands.json")
            commands.unlink(missing_ok=True)
            with log.open("wb") as stream:
                result = subprocess.run(
                    args,
                    cwd=sdk,
                    env=env,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    timeout=600,
                    check=False,
                )
            lines = log.read_text("utf8", errors="replace").splitlines()
            record["memory"][role] = [
                " ".join(line.split())[:120]
                for line in lines
                if re.match(r"^\s*[\w.-]+:\s+\d+\s+[KMG]?B\s+\d+\s+[KMG]?B", line)
            ][:24]
            # The quality gates need CMake's source list after the build folder is gone.
            if (dest / "compile_commands.json").is_file():
                shutil.copyfile(dest / "compile_commands.json", commands)
            elfs = list(dest.glob("*.elf"))
            if result.returncode or len(elfs) != 1:
                raise ValueError(f"{role} build failed or missing unique ELF. Inspect {log}")
            record["runners"][role] = runner_settings(dest)
            record["ports"][role] = compiled_ports(dest, sdk, target)
            record["headers"][role] = checked_headers(sdk, target, record["ports"][role])
            image = inside(out, role + ".elf")
            shutil.copyfile(elfs[0], image)
            record["images"][role] = digest(image.read_bytes())
    if project_sdk(root) != sdk or fingerprint(root) != record["inputs"]:
        raise ValueError("Project changed during build. Rebuild")
    save(out / "build.json", record)
    return record


def current_build(root, brief):
    record = load_json(inside(root, "build/build.json"))
    if record["inputs"] != fingerprint(root) or record["sdk"] != brief.sdk:
        raise ValueError("Project changed since build")
    if set(record["images"]) != {t.role for t in brief.targets}:
        raise ValueError("Incomplete build")
    sdk = project_sdk(root)
    if sdk_version(sdk) != brief.sdk:
        raise ValueError("SDK changed since build")
    if record.get("ports"):
        for files in (*record["ports"].values(), *record.get("headers", {}).values()):
            for rel, sha in files.items():
                if (
                    not rel.startswith("examples/_boards/")
                    or digest(inside(sdk, rel).read_bytes()) != sha
                ):
                    raise ValueError(f"SDK board source changed: {rel}")
    for role, sha in record["images"].items():
        if sha != digest(inside(root, f"build/{role}.elf").read_bytes()):
            raise ValueError(f"{role} ELF changed")
    return record
