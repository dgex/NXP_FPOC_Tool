"""Auto-select the stdio jlink server. Native MCU-Link operations live only here."""

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

from . import environment, probes
from .build import current_build
from .project import Brief, digest, inside, load_json
from .workspace import ENGINE


def tool(name, description, **fields):
    return {
        "name": name,
        "description": description,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": list(fields),
            "properties": {k: {"type": "string", "description": v} for k, v in fields.items()},
        },
    }


TOOLS = [
    tool("check_setup", "Read host USB metadata and report missing debugger dependencies."),
    tool(
        "set_device",
        "Validate the current build and bind the exact MCU-Link serial.",
        project="Absolute FPOC project directory",
        role="Built role",
        serial="USB serial",
    ),
    tool(
        "snapshot",
        "Attach, halt, capture registers and backtrace, then detach. May resume the core.",
        serial="Confirmed probe serial",
        sha256="ELF digest returned by set_device",
    ),
    tool(
        "flash",
        "Program the selected role through LinkServer. Requires user authorization.",
        serial="Confirmed probe serial",
        sha256="ELF digest returned by set_device",
    ),
]


def binding(root, role, probe):
    if not root.is_absolute():
        raise ValueError("Use an absolute project path")
    brief = Brief.model_validate(load_json(inside(root, "brief.json")))
    record = current_build(root, brief)
    settings = record.get("runners", {}).get(role, {}).get("linkserver", {})
    device = settings.get("device", "")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]*:[A-Za-z0-9_.+-]+", device):
        raise ValueError("Missing exact LinkServer MCU:BOARD in build. Rebuild with SDK runners")
    board = device.split(":")[1].upper()
    observed = re.search(r"\bFRDM-[A-Z0-9-]+", probe["product"].upper())
    if observed and observed[0] != board:
        raise ValueError("USB board and SDK runner disagree")
    target = next((t for t in brief.targets if t.role == role), None)
    if target is None:
        raise ValueError("Unknown project role")
    name, _, core = target.board.partition("@")
    if board.startswith("FRDM-") and board.replace("-", "").lower() != name.lower():
        raise ValueError("Project and LinkServer board disagree")
    if core and settings.get("core", core) != core:
        raise ValueError("Project and LinkServer core disagree")
    return {
        "project": str(root),
        "role": role,
        "serial": probe["serial"],
        "device": device,
        "core": settings.get("core"),
        "sha256": record["images"][role],
    }


def program(target):
    image = inside(Path(target["project"]), f"build/{target['role']}.elf").read_bytes()
    if digest(image) != target["sha256"]:
        raise ValueError("ELF changed after selection")
    with tempfile.TemporaryDirectory() as tmp:
        elf, hexfile = Path(tmp) / "image.elf", Path(tmp) / "image.hex"
        elf.write_bytes(image)
        subprocess.run(
            ["arm-none-eabi-objcopy", "-O", "ihex", str(elf), str(hexfile)],
            capture_output=True,
            check=True,
            timeout=30,
        )
        result = subprocess.run(
            [
                "LinkServer",
                "flash",
                "--probe",
                target["serial"],
                target["device"],
                "load",
                str(hexfile),
            ],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=180,
            check=False,
        )
        return result.returncode != 0, (result.stdout + result.stderr)[-4000:]


def snapshot(target):
    """One bounded attach using the SDK runner's LinkServer GDB options."""
    gdb = shutil.which("arm-none-eabi-gdb") or shutil.which("gdb-multiarch")
    if not gdb:
        raise ValueError("Install Arm GDB for a runtime snapshot")
    image = inside(Path(target["project"]), f"build/{target['role']}.elf")
    if digest(image.read_bytes()) != target["sha256"]:
        raise ValueError("ELF changed after selection")
    core = target["core"]
    if not core or not re.fullmatch(r"[a-zA-Z0-9_]+", core):
        raise ValueError("Snapshot requires an explicit SDK runner core")
    with socket.socket() as debug, socket.socket() as semi:
        debug.bind(("127.0.0.1", 0))
        semi.bind(("127.0.0.1", 0))
        port, semihost = str(debug.getsockname()[1]), str(semi.getsockname()[1])
    command = [
        "LinkServer",
        "gdbserver",
        "--probe",
        target["serial"],
        "--gdb-port",
        port,
        "--semihost-port",
        semihost,
        "-c",
        core,
        target["device"],
        "--attach",
    ]
    with (
        tempfile.TemporaryFile() as log,
        subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT
        ) as server,
    ):
        try:
            result = subprocess.run(
                [
                    gdb,
                    "-nx",
                    "-batch",
                    "-iex",
                    "set auto-load off",
                    str(image),
                    "-ex",
                    "set tcp auto-retry on",
                    "-ex",
                    "set tcp connect-timeout 10",
                    "-ex",
                    f"target remote 127.0.0.1:{port}",
                    "-ex",
                    "info registers",
                    "-ex",
                    "bt 16",
                    "-ex",
                    "detach",
                ],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=30,
                check=False,
            )
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
        log.seek(0)
        detail = log.read().decode(errors="replace")[-2000:] if result.returncode else ""
        return result.returncode != 0, detail + (result.stdout + result.stderr)[-6000:]


class Native:
    def __init__(self):
        self.target = None

    def call(self, name, args):
        if name == "set_device":
            self.target = None
        state = probes.detect(os.getenv("FPOC_PROBE_SERIAL"))
        probe = state["selected"]
        if name == "check_setup":
            if probe and probe["backend"] != "linkserver":
                state["status"] = "blocked"
                state["missing"].append(
                    "restart MCP with the selected probe and backend configured"
                )
            return False, json.dumps({"server": "fpoc-linkserver", **state})
        if state["status"] != "selected" or probe["backend"] != "linkserver":
            self.target = None
            raise ValueError("Check probe selection and dependencies. Restart MCP after changes")
        if args["serial"] != probe["serial"]:
            self.target = None
            raise ValueError("Probe serial mismatch")
        if name == "set_device":
            self.target = binding(Path(args["project"]), args["role"], probe)
            return False, json.dumps(self.target)
        if name in ("flash", "snapshot"):
            target, self.target = self.target, None
            if not target or args["sha256"] != target["sha256"]:
                raise ValueError("Call set_device and confirm the ELF digest first")
            if binding(Path(target["project"]), target["role"], probe) != target:
                raise ValueError("Selection changed")
            return program(target) if name == "flash" else snapshot(target)
        raise ValueError("Unsupported tool")


def serve(stream, output):
    native = Native()
    for line in stream:
        try:
            req = json.loads(line)
            if not isinstance(req, dict) or "id" not in req:
                continue
            method = req.get("method")
            params = req.get("params", {})
            response = {"jsonrpc": "2.0", "id": req["id"]}
            if method == "initialize":
                version = params.get("protocolVersion")
                if version not in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"):
                    version = "2025-11-25"
                result = {
                    "protocolVersion": version,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "fpoc-linkserver", "version": "1.0"},
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                try:
                    error, message = native.call(params["name"], params.get("arguments", {}))
                except (
                    ValueError,
                    KeyError,
                    TypeError,
                    OSError,
                    subprocess.SubprocessError,
                ) as exc:
                    error, message = True, str(exc)
                result = {"isError": error, "content": [{"type": "text", "text": message}]}
            else:
                response["error"] = {"code": -32601, "message": "Unknown method"}
            if "error" not in response:
                response["result"] = result
        except (ValueError, TypeError, AttributeError):
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Invalid request"},
            }
        print(json.dumps(response), file=output, flush=True)


def main():
    os.chdir(ENGINE)
    environment.load_paths()
    state = probes.detect(os.getenv("FPOC_PROBE_SERIAL"))
    device = state["selected"]
    if state["status"] == "selected" and device["backend"] != "linkserver":
        from .vero_jlink import jlink_entry

        entry = jlink_entry({})
        env = dict(os.environ, PROBE_TYPE=device["backend"])
        if device["interface"]:
            env["OPENOCD_INTERFACE"] = device["interface"]
        return subprocess.run([entry["command"], *entry["args"]], check=False, env=env).returncode
    serve(sys.stdin, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
