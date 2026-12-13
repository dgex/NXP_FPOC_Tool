"""Bind a project to a trusted MCUXpresso west workspace."""

import configparser
import hashlib
import json
import os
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


def manifest_digest(sdk, manifest):
    """Preserve the West metadata digest used by existing sdk.json attachments."""
    config = (sdk.parent / ".west/config").read_bytes()
    digest = hashlib.sha256()

    def visit(directory):
        with os.scandir(directory) as entries:
            ordered = sorted(entries, key=lambda item: item.name)
        for entry in ordered:
            if entry.name in {".git", ".venv", "__pycache__"}:
                continue
            if entry.is_symlink() or (
                os.name == "nt" and Path(entry.path).resolve() != Path(entry.path)
            ):
                raise ValueError(f"Linked SDK entry: {entry.path}")
            if entry.is_dir():
                visit(entry.path)
            elif entry.is_file():
                name = os.path.relpath(entry.path, manifest).replace(os.sep, "/")
                digest.update(name.encode() + b"\0")
                with open(entry.path, "rb") as stream:
                    digest.update(hashlib.file_digest(stream, "sha256").digest())
            else:
                raise ValueError(f"Invalid SDK file: {entry.path}")

    visit(manifest)
    return hashlib.sha256(config + b"\0" + digest.hexdigest().encode()).hexdigest()


def project_sdk(root):
    reference = inside(root, "sdk.json")
    if reference.exists():
        try:
            data = json.loads(reference.read_bytes())
            source = Path(data["workspace"])
            if not source.is_absolute() or source.resolve() != source:
                raise ValueError("Expected an absolute workspace path without links")
            sdk, manifest = workspace(source)
            if (
                sdk_version(sdk) != data["version"]
                or manifest_digest(sdk, manifest) != data["manifest_sha256"]
            ):
                raise ValueError("SDK release or west manifest changed")
            return sdk
        except (KeyError, TypeError, ValueError, OSError) as exc:
            raise ValueError(
                f"{exc}. Run fpoc attach-sdk {root.name} --sdk PATH --replace"
            ) from exc
    # Existing projects retain the original snapshot and build identity.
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


def attach(root, brief, source, *, replace=False):
    reference = inside(root, "sdk.json")
    if inside(root, "sdk").exists() or (reference.exists() and not replace):
        raise ValueError("Project SDK already exists. Only shared references support --replace.")
    sdk, manifest = workspace(source)
    if any(root.resolve().is_relative_to(folder) for folder in (sdk, manifest)):
        raise ValueError("Project must be outside the SDK")
    validate(sdk, brief)
    data = {
        "workspace": str(sdk.parent),
        "version": brief.sdk,
        "manifest_sha256": manifest_digest(sdk, manifest),
        "attachment_id": uuid.uuid4().hex,
    }
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        staged = Path(tmp) / "sdk.json"
        staged.write_text(json.dumps(data, indent=2) + "\n", "utf8")
        if replace:
            staged.replace(reference)
        else:
            os.link(staged, reference)
    return sdk
