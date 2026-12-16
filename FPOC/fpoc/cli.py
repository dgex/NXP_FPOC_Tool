import json
import os
import shutil
import subprocess
from pathlib import Path

import click

from . import catalog, debug, environment, evidence, library, nxp, quality, workspace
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
        if workspace.active():
            parent = Path.cwd().parent
        elif workspace.ENGINE.parent.name == "nxp-fpoc":
            parent = Path.home() / "Projects"
        else:
            parent = workspace.ENGINE.parent / "Projects"
    emit(workspace.scaffold(name, parent))


FILE_PATH = click.Path(exists=True, dir_okay=False, path_type=Path)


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


@library_commands.command("index")
@click.option("--budget", default=240, type=click.IntRange(10, 1800), help="Seconds per run")
def index_documents(budget):
    """Build the page index of all references. Rerun to continue a large manual."""
    emit(library.index_documents(budget))


@library_commands.command("status")
def index_status():
    """Show indexed documents, coverage and pages that need OCR."""
    emit(library.index_status())


@library_commands.command("query")
@click.argument("terms")
@click.option("--top", default=8, type=click.IntRange(1, 50))
@click.option("--any", "any_term", is_flag=True, help="Match any term instead of all terms")
@click.option("--role", type=click.Choice(sorted(library.ROLES)))
def query_documents(terms, top, any_term, role):
    """Rank indexed pages by search terms."""
    emit(library.query(terms, top, any_term, role))


@library_commands.command("outline")
@click.argument("doc")
@click.option("--grep")
@click.option("--max", "limit", default=200, type=click.IntRange(1, 5000))
def outline_document(doc, grep, limit):
    """Show the bookmarks of one indexed document with their pages."""
    emit(library.outline(doc, grep, limit))


@library_commands.command("page")
@click.argument("doc")
@click.argument("number", type=click.IntRange(1))
@click.option("--to", "last", type=click.IntRange(1), help="Last page, at most 5 pages")
def read_page(doc, number, last):
    """Read one indexed page, or up to five."""
    emit(library.page(doc, number, last))


@library_commands.command("cite")
@click.argument("doc")
@click.argument("number", type=click.IntRange(1))
def cite_page(doc, number):
    """Confirm that a document and page exist before citing them."""
    result = library.cite(doc, number)
    emit(result)
    if not result["valid"]:
        raise click.ClickException("Invalid citation")


@library_commands.command("check-citations")
@click.argument("files", nargs=-1, required=True, type=FILE_PATH)
def check_citations(files):
    """Check every doc and page citation in JSON files against the index."""
    result = library.check_citations(files)
    emit(result)
    if not result["passed"]:
        raise click.ClickException("Citations reference missing documents or pages")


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


@cli.command()
@click.option("--serial", help="Exact USB probe serial")
def probe(serial):
    """Identify the debugger from OS USB metadata without connecting to the target."""
    from .probes import detect

    emit(detect(serial or os.getenv("FPOC_PROBE_SERIAL")))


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
@click.option("--hfsr", help="HardFault status register (0x... or decimal)")
@click.option("--cfsr", help="Configurable fault status register")
@click.option("--bfar", help="BusFault address register")
@click.option("--mmfar", help="MemManage fault address register")
@click.option("--sfsr", help="SecureFault status register (Armv8-M)")
@click.option("--sfar", help="SecureFault address register (Armv8-M)")
@click.option("--xpsr", help="xPSR at the halt")
@click.option("--lr", help="EXC_RETURN in LR at fault entry")
@click.option(
    "--stacked",
    nargs=8,
    metavar="R0 R1 R2 R3 R12 LR PC xPSR",
    help="The eight hardware-stacked words in order",
)
@click.option("--elf", type=FILE, help="The ELF that ran, to resolve the stacked PC and LR")
def fault(hfsr, cfsr, bfar, mmfar, sfsr, sfar, xpsr, lr, stacked, elf):
    """Decode Cortex-M fault registers read through the jlink MCP server. Offline only."""
    registers = {
        "hfsr": hfsr,
        "cfsr": cfsr,
        "bfar": bfar,
        "mmfar": mmfar,
        "sfsr": sfsr,
        "sfar": sfar,
        "xpsr": xpsr,
        "lr": lr,
    }
    emit(debug.fault(registers, list(stacked) if stacked else None, elf))


@cli.group("budget")
def budget_commands():
    """Bound each flash, triage and rebuild loop. State is kept in debug/ of the project."""


milestone_option = click.option(
    "--milestone", help="Keep a separate budget for this milestone, for example the role"
)


def show_budget(result):
    emit(result)
    if result["stop"]:
        raise click.ClickException(
            "Debug budget exhausted. Run budget summary, report to the user and wait for a decision"
        )


@budget_commands.command("start")
@click.argument("name", required=False)
@milestone_option
@click.option("--max-iterations", default=5, type=click.IntRange(1, 50))
@click.option("--max-minutes", default=15.0, type=click.FloatRange(0, 240, min_open=True))
@click.option("--force-new", is_flag=True, help="Replace a stopped budget after the user decides")
def budget_start(name, milestone, max_iterations, max_minutes, force_new):
    """Create a budget. The clock starts at the first flash."""
    root, _ = project(name)
    show_budget(
        debug.budget(
            root,
            "start",
            milestone,
            max_iterations=max_iterations,
            max_minutes=max_minutes,
            force_new=force_new,
        )
    )


@budget_commands.command("iteration")
@click.argument("name", required=False)
@milestone_option
@click.option("--pc", required=True, help="Faulting PC or symbol, or none without a fault")
@click.option("--serial-tail", default="", help="The last console text seen")
@click.option("--note", default="")
def budget_iteration(name, milestone, pc, serial_tail, note):
    """Record one failed flash, reset, triage or rebuild round."""
    root, _ = project(name)
    show_budget(
        debug.budget(root, "iteration", milestone, pc=pc, serial_tail=serial_tail, note=note)
    )


def budget_command(command, text):
    @click.argument("name", required=False)
    @milestone_option
    def handler(name, milestone):
        root, _ = project(name)
        show_budget(debug.budget(root, command, milestone))

    handler.__doc__ = text
    budget_commands.command(command)(handler)


budget_command("flash", "Call before each flash through jlink. The first call starts the clock.")
budget_command("check", "Call at the top of each iteration. Fails once the budget is spent.")
budget_command("status", "Show the budget without changing it.")
budget_command("summary", "Write the debug summary for the user.")


@cli.group("clock")
def clock_commands():
    """Compare the core clock the board runs at with the brief's core clock target."""


@clock_commands.command("addr")
@click.argument("name", required=False)
@click.option("--role")
def clock_addr(name, role):
    """Find SystemCoreClock in the built ELF for a jlink memory read."""
    emit(debug.clock_addr(*project(name), role))


@clock_commands.command("compare")
@click.argument("name", required=False)
@click.option("--role")
@click.option("--hex", "hex_bytes", help='Four bytes as read, little endian, e.g. "80 D1 F0 08"')
@click.option("--word", help="The 32-bit value, e.g. 0x08F0D180")
@click.option("--hz", type=click.IntRange(0, 0xFFFFFFFF))
def clock_compare(name, role, hex_bytes, word, hz):
    """Check the value read at SystemCoreClock. Does not measure the crystal."""
    result = debug.clock_compare(*project(name), role, hex_bytes, word, hz)
    emit(result)
    if result.get("errors"):
        raise click.ClickException("Runtime core clock check failed. Inspect the clock layer")


@cli.command()
@click.argument("name", required=False)
@click.option("--role")
@click.option("--device", help="jlink device name, e.g. MCXN947_M33_0")
@click.option("--core", help="Core folder name, e.g. cm33_core0")
def svd(name, role, device, core):
    """Find the CMSIS-SVD file for the jlink set_svd_path tool."""
    emit(debug.svd(*project(name), role, device, core))


@cli.command("quality")
@click.argument("name", required=False)
@click.option("--role")
@click.option("--only", type=click.Choice(quality.GATES), help="Run one gate")
@click.option(
    "--file",
    "files",
    multiple=True,
    help="Limit the stub scan to this firmware/ROLE-relative file. Repeatable.",
)
def run_quality(name, role, only, files):
    """Run the stub scan, warning gate and registration check on the current build."""
    result = quality.gate(*project(name), role, only, files)
    emit(result)
    if not result["passed"]:
        raise click.ClickException("Quality gates failed. Fix the findings, rebuild and rerun")


@cli.group("deviations")
def deviation_commands():
    """Guideline deviations in deviations/ROLE/deviations.md and their approvals."""


@deviation_commands.command("list")
@click.argument("name", required=False)
@click.option("--role")
def list_deviations(name, role):
    """Show each record, its hash and whether the user approved it."""
    result = quality.deviations(*project(name), role)
    emit(result)
    if not result["passed"]:
        raise click.ClickException("Deviation records are malformed or not approved")


@deviation_commands.command("approve")
@click.argument("record")
@click.argument("name", required=False)
@click.option("--role")
@click.option("--answer", required=True, help="The user's answer, verbatim")
def approve_deviation(record, name, role, answer):
    """Record the user's answer to one deviation, bound to its current text."""
    emit(quality.approve(*project(name), record, answer, role))


@cli.command("guidelines")
@click.argument("name", required=False)
@click.option("--file", "files", multiple=True, type=FILE, help="Extra guideline. Repeatable.")
def resolve_guidelines(name, files):
    """Join the NXP C guideline with the project's guidelines/ files. Later files win."""
    root, _ = project(name)
    result = quality.guidelines(root, files)
    emit(result)
    if not result["passed"]:
        raise click.ClickException("A guideline file is missing, empty or listed twice")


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
