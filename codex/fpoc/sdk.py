"""Select and snapshot a trusted MCUXpresso west workspace for one project."""

import configparser
import os
import shutil
import tempfile
import uuid
from pathlib import Path

from .board import check_board, sdk_version
from .catalog import inside

DOWNLOAD = "https://mcuxpresso.nxp.com/"


def workspace(source):
    root = Path(source).expanduser().resolve()
    if root.name == "mcuxsdk" and (root / "MCUX_VERSION").is_file():
        root = root.parent
    sdk = inside(root, "mcuxsdk")
    config = configparser.ConfigParser(interpolation=None)
    try:
        west = root / ".west/config"
        if west.resolve() != west:
            raise ValueError("Linked west configuration")
        config.read_string(west.read_text("utf8"))
        manifest = config["manifest"]
        path = inside(root, manifest["path"])
        file = inside(path, manifest.get("file", "west.yml"))
        if path.parent != root or path == sdk or not file.is_file():
            raise ValueError("Invalid manifest path")
        for rel in ("MCUX_VERSION", "CMakeLists.txt", "cmake/extension/mcux.cmake"):
            if not inside(sdk, rel).is_file():
                raise ValueError(f"Missing {rel}")
        if not inside(sdk, "examples").is_dir():
            raise ValueError("Missing examples")
        sdk_version(sdk)
    except (OSError, KeyError, ValueError, configparser.Error) as exc:
        raise ValueError(
            f"Expected an MCUXpresso west workspace at {root} ({exc}). SDK: {DOWNLOAD}"
        ) from exc
    return sdk, path


def project_sdk(root):
    dest = inside(root, "sdk")
    if not dest.is_dir():
        raise ValueError(
            f"Missing project SDK. Run fpoc attach-sdk {root.name} --sdk PATH. SDK: {DOWNLOAD}"
        )
    return workspace(dest)[0]


def validate(sdk, brief):
    result = check_board(brief, sdk)
    if result["sdk"] != brief.sdk:
        raise ValueError(f"Brief requires SDK {brief.sdk}, found {result['sdk']}")
    if result["blocked"]:
        errors = [err for target in result["targets"] for err in target["errors"]]
        raise ValueError(" | ".join(errors[:4]))


def exclude_metadata(directory, names):
    ignored = {".git", "__pycache__", ".venv"}
    for name in set(names) - ignored:
        path = Path(directory) / name
        if path.is_symlink() or (os.name == "nt" and path.resolve() != path):
            raise ValueError(f"Cannot snapshot linked SDK entry {path}")
    return ignored


def attach(root, brief, source):
    dest = inside(root, "sdk")
    if dest.exists():
        raise ValueError("Project SDK already exists. Use a new project to switch SDKs.")
    sdk, manifest = workspace(source)
    if any(dest.resolve().is_relative_to(folder) for folder in (sdk, manifest)):
        raise ValueError("Cannot copy an SDK into itself")
    validate(sdk, brief)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp).resolve() / "sdk"
        (stage / ".west").mkdir(parents=True)
        shutil.copyfile(sdk.parent / ".west/config", stage / ".west/config")
        for folder in (sdk, manifest):
            shutil.copytree(folder, stage / folder.name, ignore=exclude_metadata)
        validate(workspace(stage)[0], brief)
        (stage / "snapshot-id").write_text(uuid.uuid4().hex, "ascii")
        stage.rename(dest)
    return dest.resolve() / "mcuxsdk"
