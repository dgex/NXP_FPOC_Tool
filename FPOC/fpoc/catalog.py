"""Small, local answers from MCUXpresso metadata and approved references."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import yaml

NAME = r"[a-z0-9][a-z0-9_-]{0,63}"
TARGET = rf"{NAME}(?:@{NAME})?"
LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def inside(root: Path, name: str) -> Path:
    """Require portable relative paths, even on a POSIX packaging host."""
    if (
        not name
        or any(p in ("", ".", "..") or p.startswith(".") for p in name.split("/"))
        or any(c in name for c in "\\:\r\n\0")
    ):
        raise ValueError(f"Invalid relative path {name!r}")
    path = root / name
    if path.resolve() != root.resolve() / name:
        raise ValueError(f"Refusing linked path {name}")
    return path


def sdk_root():
    location = os.getenv("FPOC_SDK")
    if not location:
        raise ValueError("Set FPOC_SDK to a west workspace or its mcuxsdk directory")
    root = Path(location).expanduser().resolve()
    if (root / "mcuxsdk").is_dir():
        root /= "mcuxsdk"
    if not (root / "examples").is_dir():
        raise ValueError("FPOC_SDK must contain examples/")
    return root


def metadata(path):
    for item in yaml.load_all(path.read_bytes(), Loader=LOADER):
        if not isinstance(item, dict):
            continue
        for key, val in item.items():
            if isinstance(val, dict) and isinstance(val.get("boards"), dict):
                brief = (val.get("contents") or {}).get("document", {}).get("brief", "")
                yield [str(key), " ".join(str(brief).split())[:250], val["boards"]]


def index():
    root = sdk_root()
    db = Path(".fpoc/catalog.json")
    db.parent.mkdir(exist_ok=True)
    old = json.loads(db.read_text("utf8")) if db.is_file() else {}
    cache = old.get("files", {}) if old.get("sdk") == str(root) else {}
    entries, skipped = {}, []
    for path in (root / "examples").rglob("example.yml"):
        name = path.relative_to(root).as_posix()
        if path.resolve() != path:
            continue
        stamp = [path.stat().st_mtime_ns, path.stat().st_size]
        if name in cache and cache[name][0] == stamp:
            entries[name] = cache[name]
            continue
        try:
            data = list(metadata(path))
            json.dumps(data)
            if not data:
                skipped.append(name)
            else:
                entries[name] = [stamp, data]
        except (yaml.YAMLError, ValueError, AttributeError, TypeError):
            skipped.append(name)
    tmp = db.with_suffix(".tmp")
    tmp.write_text(json.dumps({"sdk": str(root), "files": entries}, separators=(",", ":")), "utf8")
    tmp.replace(db)
    return {"indexed": len(entries), "skipped": len(skipped), "first_skipped": skipped[:3]}


def examples(target: str, query: str = "", limit: int = 5):
    if not re.fullmatch(TARGET, target):
        raise ValueError("Use an SDK board ID, optionally followed by @core")
    root = sdk_root()
    db = Path(".fpoc/catalog.json")
    if not db.is_file() or (data := json.loads(db.read_text("utf8")))["sdk"] != str(root):
        raise ValueError("Run fpoc index for this SDK first")
    words = re.findall("[a-z0-9]+", query.lower())
    hits = []
    for path, (_, items) in data["files"].items():
        for key, brief, boards in items:
            name = f"{key} {path}".lower()
            if not all(w in name or w in brief.lower() for w in words):
                continue
            for board, flags in boards.items():
                if target not in (board, str(board).split("@")[0]):
                    continue
                local = (root / path).with_name("CMakeLists.txt").is_file()
                score = (
                    sum(w in name for w in words) * 4
                    + 2 * local
                    + path.startswith("examples/driver_examples/")
                )
                hits.append(
                    (
                        -score,
                        path,
                        {
                            "target": board,
                            "example": key,
                            "source": path,
                            "local_cmake": local,
                            "brief": brief[:150],
                            "armgcc_rules": [f for f in flags or [] if "armgcc" in str(f)][:10],
                        },
                    )
                )
    return {
        "total": len(hits),
        "matches": [h[2] for h in sorted(hits, key=lambda h: h[:2])[: max(1, min(limit, 10))]],
    }


def pdf_pages(file: Path, first: int, last: int) -> list[str]:
    """Layout text of PDF pages first to last. pdftotext is faster; pypdf needs no install."""
    if shutil.which("pdftotext"):
        run = subprocess.run(
            ["pdftotext", "-layout", "-f", str(first), "-l", str(last), str(file), "-"],
            capture_output=True,
            timeout=20,
            check=True,
        )
        return run.stdout.decode("utf8", "replace").split("\f")
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        reader = PdfReader(file)
        return [
            reader.pages[i].extract_text(extraction_mode="layout")
            for i in range(first - 1, min(last, len(reader.pages)))
        ]
    except PyPdfError as error:
        raise ValueError(f"Could not read {file.name}") from error


def lookup(source: str, path: str, term: str, page: int = 1, limit: int = 5):
    if source == "sdk":
        root = sdk_root()
    elif source == "docs" and os.getenv("FPOC_DOCS"):
        root = Path(os.environ["FPOC_DOCS"]).resolve()
    else:
        raise ValueError("Select sdk or set FPOC_DOCS for a dedicated docs directory")
    if not term.strip() or len(term) > 120 or page < 1:
        raise ValueError("Supply a short literal search and a positive page")
    file = inside(root, path)
    if not file.is_file():
        raise ValueError(f"Missing file {path}")
    pdf = file.suffix.lower() == ".pdf"
    if pdf:
        pages = pdf_pages(file, page, page + 3)
    elif (
        file.suffix.lower()
        in {
            ".md",
            ".rst",
            ".txt",
            ".c",
            ".h",
            ".cpp",
            ".hpp",
            ".yml",
            ".yaml",
            ".cmake",
            ".conf",
            ".dts",
            ".ld",
        }
        and file.stat().st_size <= 16_000_000
    ):
        pages = [file.read_text("utf8", errors="replace")]
    else:
        raise ValueError("Expected PDF or source/document text up to 16 MB")
    hits = []
    for number, body in enumerate(pages, page):
        lines = body.splitlines()
        for i, line in enumerate(lines):
            column = line.casefold().find(term.casefold())
            if column >= 0:
                # Schematic sheets can span thousands of columns. Keep the hit in view.
                start = max(0, column - (180 - len(term)) // 2) if pdf or len(line) > 180 else 0
                context = lines[max(0, i - 1) : i + 2]
                hit = {
                    "line": i + 1,
                    "excerpt": "\n".join(s[start : start + 180].rstrip() for s in context),
                }
                if pdf:
                    hit["page"] = number
                    hit["excerpt"] = re.sub(r"[ \t]{2,}", "  ", hit["excerpt"]).strip()
                hits.append(hit)
                if len(hits) >= max(1, min(limit, 8)):
                    return {"path": path, "matches": hits, "capped": True}
    return {"path": path, "matches": hits, "capped": False}
