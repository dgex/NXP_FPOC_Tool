"""Search project references and selected files from the shared documentation root."""

import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

from .catalog import inside
from .workspace import active

FORMATS = {".pdf", ".txt", ".md", ".csv", ".rst"}


def references():
    if not active():
        raise ValueError("Open a single-project workspace to search its references")
    root = Path.cwd()
    try:
        config = yaml.safe_load(inside(root, "hardware.yaml").read_text("utf8"))
    except yaml.YAMLError as error:
        raise ValueError("Invalid hardware.yaml") from error
    docs = config.get("documentation", {}) if isinstance(config, dict) else None
    if not isinstance(docs, dict) or docs.get("mode", "local-preferred") not in (
        "local-preferred",
        "local-only",
        "automatic",
    ):
        raise ValueError("Expected documentation with a supported mode in hardware.yaml")
    selected = docs.get("shared", [])
    if not isinstance(selected, list) or not all(isinstance(item, str) for item in selected):
        raise ValueError("Expected documentation.shared to list relative paths")
    files = {}
    for folder in ("hardware", "documents"):
        for path in sorted(inside(root, folder).rglob("*")):
            if path.is_file() and path.suffix.lower() in FORMATS:
                name = path.relative_to(root).as_posix()
                files[name] = inside(root, name)
    if selected:
        if not os.getenv("FPOC_DOCS"):
            raise ValueError("Configure FPOC_DOCS for shared references")
        shared = Path(os.environ["FPOC_DOCS"]).resolve()
        for name in selected:
            path = inside(shared, name)
            if not path.is_file() or path.suffix.lower() not in FORMATS:
                raise ValueError(f"Missing or unsupported shared document {name}")
            files["shared/" + name] = path
    return files


def extract(path):
    if path.suffix.lower() != ".pdf":
        return path.read_text("utf8", errors="replace")
    with path.open("rb") as source:
        key = hashlib.file_digest(source, "sha256").hexdigest()
    cache = Path(".fpoc") / f"{key}.txt"
    if not cache.exists():
        with tempfile.TemporaryDirectory(dir=".fpoc") as temp:
            stage = Path(temp) / "pages.txt"
            if shutil.which("pdftotext"):
                subprocess.run(
                    ["pdftotext", "-layout", "-enc", "UTF-8", str(path), str(stage)],
                    check=True,
                    timeout=300,
                )
            else:
                from pypdf import PdfReader
                from pypdf.errors import PyPdfError

                try:
                    reader = PdfReader(path)
                    with stage.open("w", encoding="utf8") as output:
                        for page in reader.pages:
                            output.write(page.extract_text() + "\f")
                except PyPdfError as error:
                    raise ValueError(f"Could not read {path.name}") from error
            stage.replace(cache)
    return cache.read_text("utf8")


def search(term, limit):
    term = term.strip()
    if not 1 <= len(term) <= 120:
        raise ValueError("Supply a short search term")
    hits = []
    unreadable = []
    for name, path in references().items():
        body = extract(path)
        if not body.strip():
            unreadable.append(name)
        for number, page in enumerate(body.split("\f"), 1):
            for line, text in enumerate(page.splitlines(), 1):
                column = text.casefold().find(term.casefold())
                if column < 0:
                    continue
                start = max(0, column - 60)
                hits.append(
                    {
                        "path": name,
                        "page": number,
                        "line": line,
                        "excerpt": text[start : start + 240].strip(),
                    }
                )
                if len(hits) >= limit:
                    return {"matches": hits, "capped": True, "no_text": unreadable}
    return {"matches": hits, "capped": False, "no_text": unreadable}
