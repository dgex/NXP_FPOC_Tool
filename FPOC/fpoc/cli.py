import json
import os
import shutil
import subprocess
from pathlib import Path

import click

from . import catalog, environment, evidence, library, nxp, workspace
from . import sdk as project_sdks
from .board import check_board
from .build import build, doctor
from .project import Brief, create, load_json, project


def emit(data):
    click.echo(json.dumps(data, indent=2))


@click.group()
@click.pass_context
def cli(ctx):
    """Create and verify MCUXpresso fast proofs of concept. Run from the workspace root."""

    if ctx.invoked_subcommand not in ("configure", "setup"):
        current = workspace.active()
        environment.load_paths(workspace.ENGINE if current else None)
        if current:
            shared = workspace.ENGINE / nxp.SETTINGS
            if shared.is_file() and not nxp.SETTINGS.exists():
                tools = load_json(shared).get("tools")
                if tools:
                    os.environ.setdefault("MCUX_CONFIG_TOOLS_PATH", tools)
            if ctx.invoked_subcommand == "doctor" and Path("sdk.json").is_file():
                os.environ["FPOC_SDK"] = load_json(Path("sdk.json"))["workspace"]


DIRECTORY = click.Path(exists=True, file_okay=False, path_type=Path)


@cli.command()
@click.argument("name")
@click.option("--parent", type=Path, help="Parent directory for the new workspace")
def new(name, parent):
    """Create an independent project folder alongside the toolkit."""
    if parent is None:
        parent = Path.cwd().parent if workspace.active() else workspace.ENGINE.parent / "Projects"
    emit(workspace.scaffold(name, parent))


@cli.group("library")
def library_commands():
    """Read project documents and selected shared references."""


@library_commands.command("list")
def list_documents():
    """Show available references in search order."""
    emit(list(library.references()))


@library_commands.command("search")
@click.argument("term")
@click.option("--limit", type=click.IntRange(1, 50), default=5)
def search_documents(term, limit):
    """Find literal labels with short excerpts and PDF page numbers."""
    emit(library.search(term, limit))


@cli.command()
def setup():
    """Guide first-time SDK and build tool setup without touching hardware."""
    saved = load_json(environment.SETTINGS) if environment.SETTINGS.is_file() else {}

    def folder(key, label, required=False):
        if os.getenv(key):
            click.echo(f"Using {key} from the environment")
            return Path(os.environ[key]).expanduser()
        default = saved.get(key) or (None if required else "")
        value = click.prompt(label, default=default, type=str, show_default=bool(default))
        value = value.strip().strip("\"'")
        if not value and not required:
            return None
        path = Path(value).expanduser()
        if not value or not path.is_dir():
            raise click.ClickException(f"Directory missing for {key}. Run setup again.")
        return path

    click.echo("Use an existing MCUXpresso west workspace. Press Enter for defaults.")
    sdk = folder("FPOC_SDK", "SDK workspace or mcuxsdk folder", required=True)
    root = sdk / "mcuxsdk" if (sdk / "mcuxsdk").is_dir() else sdk
    if not (root / "MCUX_VERSION").is_file() or not (root / "examples").is_dir():
        raise click.ClickException("Expected MCUX_VERSION and examples/ in the SDK root")
    west = folder("FPOC_WEST_BIN", "Folder containing west (blank for PATH)")
    arm = folder("ARMGCC_DIR", "Arm GNU root containing bin (blank for PATH)")
    for directory, tool in ((west, "west"), (arm / "bin" if arm else None, "arm-none-eabi-gcc")):
        if directory and not shutil.which(tool, path=str(directory)):
            raise click.ClickException(f"Cannot find {tool} in {directory}")
    docs = Path(saved["FPOC_DOCS"]) if saved.get("FPOC_DOCS") else None
    environment.configure(sdk, docs, west, arm)
    environment.load_paths()
    summary = catalog.index()
    state = doctor()
    missing = [
        t for t in ("west", "arm-none-eabi-gcc", "cmake", "ninja", "git") if not state["tools"][t]
    ]
    click.echo(f"SDK {state['sdk']}   Indexed {summary['indexed']} example files")
    if missing:
        click.echo("Missing build tools on PATH: " + ", ".join(missing), err=True)
    click.echo("Next, run uv run --locked fpoc doctor and check your board with fpoc find.")


@cli.command()
@click.option("--sdk", required=True, type=DIRECTORY)
@click.option("--west-bin", type=DIRECTORY)
@click.option("--armgcc", type=DIRECTORY)
@click.option("--docs", type=DIRECTORY)
def configure(sdk, west_bin, armgcc, docs):
    """Replace workspace paths and index the SDK. Include all desired options."""
    environment.configure(sdk, docs, west_bin, armgcc)
    environment.load_paths()
    emit(catalog.index())


FILE = click.Path(exists=True, dir_okay=False, path_type=Path)


@cli.command("nxp")
@click.option("--tools", type=DIRECTORY)
def vendor(tools):
    """Verify the included NXP components and optionally register Config Tools."""
    emit(nxp.setup(tools))


@cli.command()
@click.argument("board")
@click.argument("revision")
@click.option("--pdf", type=FILE)
@click.option("--netlist", type=FILE)
@click.option("--bom", type=FILE)
def documents(board, revision, pdf, netlist, bom):
    """Replace a board revision's local schematic, netlist and BOM index."""
    emit(nxp.index_docs(board, revision, pdf, netlist, bom))


@cli.command()
@click.argument("board")
@click.argument("revision")
@click.argument("term")
def trace(board, revision, term):
    """Find exact refdes, net, node or PDF label."""
    emit(nxp.lookup(board, revision, term))


@cli.command()
@click.argument("name", required=False)
@click.argument("role", required=False)
def generate(name, role):
    """Stage a separate Config Tools candidate for review. Never edit SDK or app."""
    if role is None:
        role, name = name, None
    if not role:
        raise click.UsageError("Supply a role")
    root, brief = project(name)
    os.environ["FPOC_SDK"] = str(project_sdks.project_sdk(root))
    emit(nxp.generate(root, brief, role))


@cli.command()
@click.argument("board")
@click.argument("pad")
def pin(board, pad):
    """Look up one pad in the NXP board's default package."""
    emit(nxp.device_pin(board, pad))


@cli.command("doctor")
def inspect_tools():
    """Locate SDK and development tools."""
    emit(doctor())


def select_project_sdk(ctx, param, name):
    if name or (workspace.active() and Path("brief.json").is_file()):
        root, _ = project(name)
        os.environ["FPOC_SDK"] = str(project_sdks.project_sdk(root))


project_option = click.option(
    "--project",
    callback=select_project_sdk,
    expose_value=False,
    help="Use the SDK attached to this project for discovery.",
)


@cli.command()
@project_option
def index():
    """Refresh local MCUXpresso example metadata from FPOC_SDK."""
    emit(catalog.index())


@cli.command()
@click.argument("target")
@click.argument("query", default="")
@click.option("--limit", default=5)
@project_option
def find(target, query, limit):
    """Find example candidates for board[@core]."""
    emit(catalog.examples(target, query, limit))


@cli.command()
@click.argument("source", type=click.Choice(["sdk", "docs"]))
@click.argument("path")
@click.argument("term")
@click.option("--page", default=1)
@project_option
def cite(source, path, term, page):
    """Search a single relative document or source file."""
    emit(catalog.lookup(source, path, term, page))


@cli.command()
@click.argument("brief", default="brief.json", type=click.Path(exists=True, path_type=Path))
@click.option("--sdk", type=Path)
def check(brief, sdk):
    """Check a brief against the installed SDK board port before coding."""
    b = Brief.model_validate(load_json(brief))
    current = workspace.active()
    if current and current != b.name:
        raise ValueError(f"Use name {current} in the project brief")
    root = Path.cwd() if current else Path("output") / b.name
    if brief.resolve() == (root / "brief.json").resolve():
        source = project_sdks.project_sdk(root)
    else:
        source = sdk or os.getenv("FPOC_SDK")
    if not source:
        raise click.ClickException(f"Select --sdk PATH. SDK: {project_sdks.DOWNLOAD}")
    result = check_board(b, project_sdks.workspace(source)[0])
    emit(result)
    if result["blocked"]:
        raise click.ClickException("Resolve the SDK or resource conflicts before building")


@cli.command()
@click.argument("brief", type=click.Path(exists=True, path_type=Path))
@click.option("--sdk", required=True, type=Path, help="User-selected MCUXpresso west workspace")
def init(brief, sdk):
    """Validate a project JSON brief and generate isolated firmware starters."""
    b = Brief.model_validate(load_json(brief))
    result = create(b, sdk)
    root, brief = project(b.name)
    if workspace.active():
        workspace.refresh(root, brief, evidence.status(root, brief))
    if b.checks:
        evidence.render(root, brief)
    emit(result)


@cli.command("attach-sdk")
@click.argument("name", required=False)
@click.option("--sdk", required=True, type=Path)
@click.option("--replace", is_flag=True, help="Rebind a shared SDK and invalidate prior builds.")
def attach_sdk(name, sdk, replace):
    """Add a validated SDK to an existing project without replacing firmware."""
    root, brief = project(name)
    attached = project_sdks.attach(root, brief, sdk, replace=replace)
    emit(
        {
            "sdk": str(attached.parent),
            "next": f"fpoc build {name}" if name else "python run.py build",
        }
    )


@cli.command()
def schema():
    """Print the brief JSON schema."""
    emit(Brief.model_json_schema())


@cli.command("build")
@click.argument("name", required=False)
def compile_project(name):
    """Compile trusted firmware via west and record ELF identities."""
    root, brief = project(name)
    try:
        record = build(root, brief)
        if brief.checks:
            emit(record)
        else:
            emit(
                {
                    "images": [str(root / "build" / (role + ".elf")) for role in record["images"]],
                    "details": str(root / "build/build.json"),
                }
            )
    finally:
        if workspace.active():
            workspace.refresh(root, brief, evidence.status(root, brief))
        if brief.checks:
            evidence.render(root, brief)


@cli.command()
@click.argument("name", required=False)
def status(name):
    """Show firmware state and open issues."""
    root, brief = project(name)
    state = evidence.status(root, brief)
    workspace.refresh(root, brief, state)
    if brief.checks:
        state["report"] = evidence.render(root, brief, state)
    emit(state)


def show_results(kind, results):
    emit({"kind": kind, "results": results})
    if not all(item["passed"] for item in results.values()):
        raise click.ClickException("Acceptance checks failed or incomplete")


@cli.command()
@click.argument("name", required=False)
@click.argument("file", required=False, type=FILE)
def replay(name, file):
    """Analyze JSONL offline. Never promote a replay to hardware evidence."""
    if file is None:
        if not name:
            raise click.UsageError("Supply a replay file")
        file, name = Path(name), None
    _, brief = project(name)
    show_results("replay", evidence.evaluate(brief, file.read_bytes()))


@cli.command()
def ports():
    """List local ports without opening them."""
    from serial.tools.list_ports import comports

    emit([{"port": p.device, "description": p.description} for p in comports()])


@cli.command()
@click.argument("name", required=False)
@click.option("--port", required=True)
@click.option("--baud", default=115200, type=click.IntRange(1, 10000000))
@click.option("--seconds", default=15, type=click.IntRange(1, 600))
@click.option("--operator", required=True)
@click.option(
    "--confirm-flashed",
    is_flag=True,
    required=True,
    help="I verified every board and flashed the current ELFs.",
)
@click.option(
    "--send-echo8", is_flag=True, help="After the SDK eDMA banner, transmit ten 8-byte test blocks."
)
def capture(name, port, baud, seconds, operator, confirm_flashed, send_echo8):
    """Read one complete serial window. Opening a serial port may reset the board."""
    root, brief = project(name)
    try:
        show_results(
            "serial",
            evidence.capture(
                root,
                brief,
                port,
                baud,
                seconds,
                operator,
                send_echo8,
                lambda: click.echo("Port open. Reset or trigger the board now.", err=True),
            ),
        )
    finally:
        if workspace.active():
            workspace.refresh(root, brief, evidence.status(root, brief))
        if brief.checks:
            evidence.render(root, brief)


@cli.command()
@click.argument("name", required=False)
@click.option(
    "--reviewed",
    is_flag=True,
    required=True,
    help="I reviewed claims, sources, debug paths and redistribution rights.",
)
@click.option(
    "--source-only", is_flag=True, help="Keep debug ELFs local. Include tested image hashes."
)
def pack(name, reviewed, source_only):
    """Produce a local handoff ZIP after manual review and passing bench checks."""
    emit(evidence.package(*project(name), source_only=source_only))


def main():
    try:
        cli(standalone_mode=False)
    except click.MissingParameter as error:
        message = error.format_message()
        if error.param and error.param.name == "sdk":
            message += f" Choose --sdk PATH. NXP SDK: {project_sdks.DOWNLOAD}"
        click.echo(f"Error: {message}", err=True)
        raise SystemExit(1) from error
    except (
        click.ClickException,
        click.Abort,
        OSError,
        ValueError,
        KeyError,
        subprocess.SubprocessError,
    ) as error:
        click.echo(f"Error: {error}", err=True)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
