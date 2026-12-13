"""The on-disk contract shared by the CLI, agents and evidence recorder."""

import hashlib
import json
import re
import tempfile
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from . import workspace
from .board import conflicts
from .catalog import NAME, TARGET, inside
from .sdk import attach
from .seeds import seed

Id = Annotated[str, StringConstraints(pattern=f"^{NAME}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Number = int | Annotated[float, Field(strict=True, allow_inf_nan=False)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Route(Strict):
    ip: Text
    signal: Text
    endpoint: Text | None = None


class Clock(Strict):
    id: Text
    hz: int = Field(gt=0)
    config: Annotated[str, StringConstraints(pattern=r"^BOARD_BootClock[A-Za-z0-9_]+$")]
    tol_pct: float = Field(default=0, ge=0, le=5, allow_inf_nan=False)
    core: bool = False


class NxpPlan(Strict):
    part: Text
    flexcomm_console_hz: int | None = Field(default=None, gt=0)
    routes: dict[Text, Route] = Field(default_factory=dict, max_length=128)
    clocks: list[Clock] = Field(default_factory=list, max_length=32)
    mcu_ref: Text | None = None


class Target(Strict):
    nxp: NxpPlan | None = None
    role: Id
    board: Annotated[str, StringConstraints(pattern=f"^{TARGET}$")]
    config: Id
    seed: Annotated[
        str,
        StringConstraints(
            pattern=r"^(demo_apps/hello_world|driver_examples(/[A-Za-z0-9_-]+){2,6})$"
        ),
    ] = "demo_apps/hello_world"
    profile: Literal["rk055mhd091"] | None = None
    board_name: Text | None = None
    package_id: Text | None = None
    seed_pins: dict[Text, Text] = Field(default_factory=dict)
    revision: Text | None = None
    # Keys identify exclusive resources within a physical board.
    resources: dict[Text, list[Text]] = Field(default_factory=dict)
    review: Text | None = None


class Check(Strict):
    id: Id
    procedure: Text
    unit: Text
    minimum: Number | None = None
    maximum: Number | None = None
    samples: int = Field(default=1, ge=1, le=1000000)

    @model_validator(mode="after")
    def bounds(self):
        if self.minimum is self.maximum is None:
            raise ValueError("A check needs at least one numeric bound")
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError("Inverted bounds")
        return self


class Brief(Strict):
    name: Id
    goal: Text
    sdk: Text
    targets: list[Target] = Field(min_length=1, max_length=8)
    checks: list[Check] = Field(default_factory=list, max_length=64)
    wiring: Text | None = None
    limitations: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def unique(self):
        for ids in ([t.role for t in self.targets], [c.id for c in self.checks]):
            if len(set(ids)) != len(ids):
                raise ValueError("Duplicate role or check ID")
        return self

    def gaps(self):
        gaps = [] if self.wiring else ["Document wiring, levels and power"]
        for t in self.targets:
            if not t.revision or not t.review:
                gaps.append(f"{t.role}: confirm board revision and cite resource review")
            gaps.extend(conflicts(t))
        return gaps


def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"Repeated JSON key {key!r}")
        result[key] = value
    return result


def load_json(path):
    return json.loads(path.read_text("utf8"), object_pairs_hook=pairs)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", "utf8")
    tmp.replace(path)


def output():
    root = Path("output")
    if root.is_symlink() or root.resolve() != Path.cwd() / root:
        raise ValueError("Expected a local output directory")
    return root


def project(name=None):
    current = workspace.active()
    if current:
        if name and name.lower() != current:
            raise ValueError(f"This workspace belongs to {current}")
        name = current
        root = Path.cwd()
    else:
        if not name or not re.fullmatch(NAME, name):
            raise ValueError("Supply a project name or run from a single-project workspace")
        root = inside(output(), name)
    brief = Brief.model_validate(load_json(inside(root, "brief.json")))
    if brief.name != name:
        raise ValueError("Project and brief names differ")
    return root, brief


def create(brief, source):
    current = workspace.active()
    if current and current != brief.name:
        raise ValueError(f"Use name {current} in the project brief")
    root = Path.cwd() if current else output()
    root.mkdir(exist_ok=True)
    dest = root if current else inside(root, brief.name)
    if not current and dest.exists():
        raise ValueError(f"{dest} already exists. Resume with fpoc status {brief.name}")
    collisions = [msg for t in brief.targets for msg in conflicts(t)]
    if collisions:
        raise ValueError(" | ".join(collisions[:4]))
    with tempfile.TemporaryDirectory(dir=root) as folder:
        p = Path(folder) / brief.name
        p.mkdir()
        sdk = attach(p, brief, source)
        save(p / "brief.json", brief.model_dump(exclude_none=True))
        for t in brief.targets:
            app = p / "firmware" / t.role
            seed(app, t, sdk)
        if brief.checks:
            (p / "evidence").mkdir()
            (p / "DEMO.md").write_text(
                f"# {brief.name}\n\n{brief.goal}\n\n"
                "## Reproduce\n\nTODO Record prerequisites, build, probe selection and flashing.\n\n"
                "## Run\n\nTODO Describe the demo, expected output, recovery and limitations.\n",
                "utf8",
            )
        if current:
            install_starter(p, dest)
        else:
            p.rename(dest)
    return {
        "project": str(dest),
        "sdk": str(sdk.parent),
        "issues": brief.gaps(),
        "next": "python run.py build" if current else f"fpoc build {brief.name}",
    }


def install_starter(stage, root):
    # Publish the brief last so other commands only see a complete project.
    lock = root / ".fpoc/init.lock"
    lock.mkdir()
    moved = []
    try:
        entries = sorted(stage.iterdir(), key=lambda path: path.name == "brief.json")
        for path in entries:
            if inside(root, path.name).exists():
                raise ValueError(f"{path.name} already exists. Resume with fpoc status")
        for path in entries:
            path.rename(root / path.name)
            moved.append(path)
    except BaseException:
        for path in reversed(moved):
            (root / path.name).rename(path)
        raise
    finally:
        lock.rmdir()


def sources(root):
    """Only application source files belong in firmware/, never a build directory."""
    files = {}
    base = inside(root, "firmware")
    for f in sorted(base.rglob("*")):
        path = f.relative_to(root).as_posix()
        inside(root, path)
        if f.is_dir():
            continue
        if f.name not in {"CMakeLists.txt", "Kconfig"} and f.suffix.lower() not in {
            ".c",
            ".cpp",
            ".h",
            ".hpp",
            ".s",
            ".ld",
            ".conf",
            ".cmake",
            ".inc",
            ".md",
            ".txt",
        }:
            raise ValueError(f"Unexpected firmware file {path}")
        files[path] = digest(f.read_bytes())
    return files


def fingerprint(root):
    files = sources(root)
    # Reattaching even the same release requires a new build and bench evidence.
    key = "sdk.json" if inside(root, "sdk.json").exists() else "sdk/snapshot-id"
    files[key] = digest(inside(root, key).read_bytes())
    if (root / workspace.MARKER).is_file():
        files["hardware.yaml"] = digest(inside(root, "hardware.yaml").read_bytes())
    files["brief.json"] = digest((root / "brief.json").read_bytes())
    return digest(json.dumps(files, sort_keys=True).encode())
