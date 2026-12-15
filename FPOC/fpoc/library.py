"""Search project references and selected files from the shared documentation root."""

import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

from .catalog import inside
from .staged import parse, run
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


# Page index from the unmodified NXP inputs_index.py. Derived data stays in .fpoc/.
INDEX = "board-inputs/inputs_index.py"
ROLES = {"hardware": "hardware", "documents": "documents", "shared": "shared"}


def _index(args, timeout=60):
    return run(INDEX, ["--out", str(Path(".fpoc").resolve()), *args], timeout=timeout)


def index_documents(budget=240):
    """Page-index every reference. Unchanged files are skipped. Rerun to continue."""
    groups = {}
    for name, path in references().items():
        groups.setdefault(ROLES[name.split("/", 1)[0]], []).append(str(path))
    if not groups:
        raise ValueError("No references in hardware/, documents/ or documentation.shared")
    results = {}
    for role, files in sorted(groups.items()):
        code, text, _ = _index(
            ["build", *files, "--role", role, "--budget-seconds", str(budget)],
            timeout=budget + 120,
        )
        if code == 3:
            raise ValueError("pypdf is missing. Run the installer to restore dependencies")
        results[role] = {**parse(text), "complete": code != 4}
    done = all(r["complete"] for r in results.values())
    return {
        "roles": results,
        "complete": done,
        "next": "Run library index again to continue" if not done else "Use library query",
    }


def index_status():
    return parse(_index(["status"])[1])


def query(terms, top=8, any_term=False, role=None):
    args = ["search", terms, "--top", str(top)]
    if any_term:
        args.append("--any")
    if role:
        args += ["--role", role]
    _, text, _ = _index(args)
    hits = []
    for line in text.splitlines():
        if line.startswith("HIT["):
            fields = dict(item.split("=", 1) for item in line.split("]=", 1)[1].split(" ", 2))
            hits.append({"doc": fields["doc"], "page": int(fields["page"]), "file": fields["file"]})
        elif line.startswith("  SNIPPET: ") and hits:
            hits[-1]["snippet"] = line[len("  SNIPPET: ") :]
    return {"query": terms, "hits": hits}


def outline(doc, grep=None, limit=200):
    args = ["outline", "--doc", doc, "--max", str(limit)]
    if grep:
        args += ["--grep", grep]
    return parse(_index(args)[1])


def page(doc, number, last=None):
    args = ["page", "--doc", doc, "--page", str(number)]
    if last:
        args += ["--to", str(last)]
    code, text, _ = _index(args)
    if code:
        raise ValueError(text.strip().splitlines()[-1])
    pages, current, body = [], None, None
    for line in text.splitlines():
        if line.startswith("PAGE_DOC="):
            current = {"header": line[len("PAGE_DOC=") :]}
        elif line == "PAGE_TEXT_BEGIN":
            body = []
        elif line == "PAGE_TEXT_END" and current is not None:
            current["text"] = "\n".join(body)
            pages.append(current)
            current, body = None, None
        elif body is not None:
            body.append(line)
    return {"pages": pages}


def cite(doc, number):
    code, text, _ = _index(["cite", "--doc", doc, "--page", str(number)])
    return {**parse(text), "valid": code == 0}


def check_citations(files):
    code, text, _ = _index(["check-citations", *[str(Path(f).resolve()) for f in files]])
    return {**parse(text), "passed": code == 0}
