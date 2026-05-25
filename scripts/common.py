"""Shared helpers for the ebook-library-organizer pipeline.

Kept dependency-light so individual scripts can be run standalone.
Optional deps (pypdf, ocrmypdf) are imported lazily inside the scripts that need them.
"""
from __future__ import annotations
import csv
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

# ── path helpers ────────────────────────────────────────────────────────────

WIN_BAD = re.compile(r'[\\/:*?"<>|]')

def sanitize_filename(s: str, max_len: int = 180) -> str:
    """Make a string safe for use as a Windows filename. Collapses whitespace."""
    s = WIN_BAD.sub("_", s or "")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:max_len] or "unnamed"

def ensure_parent(p: str | Path) -> None:
    Path(p).parent.mkdir(parents=True, exist_ok=True)

# ── CSV log helpers ─────────────────────────────────────────────────────────

def append_log(path: str, fieldnames: list[str], row: dict) -> None:
    """Append one row to a CSV, writing header on first write."""
    new = not os.path.exists(path)
    ensure_parent(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        if new:
            w.writeheader()
        w.writerow(row)

def read_csv_rows(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))

def write_csv(path: str, fieldnames: list[str], rows: Iterable[dict]) -> None:
    ensure_parent(path)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

# ── tool discovery ──────────────────────────────────────────────────────────

@dataclass
class ToolPaths:
    calibre_install: Path
    calibredb: Path
    qpdf: Path | None
    ocrmypdf: Path | None
    tesseract: Path | None
    ghostscript: Path | None

def _which(name: str) -> Path | None:
    """Locate an executable on PATH. Returns None if missing."""
    from shutil import which
    p = which(name)
    return Path(p) if p else None

def find_tools(
    calibre_install: str | Path | None = None,
    qpdf_install: str | Path | None = None,
) -> ToolPaths:
    """Locate the external CLI tools we depend on.

    Order of resolution for each tool:
    1. The explicit --calibre-install / --qpdf-install override
    2. The corresponding env var (CALIBRE_INSTALL, QPDF_INSTALL)
    3. System PATH
    4. Common platform defaults (Windows Program Files, /usr/local/bin, etc.)
    """
    # Calibre
    cal_install = calibre_install or os.environ.get("CALIBRE_INSTALL")
    if cal_install:
        cal_install = Path(cal_install)
    else:
        for candidate in [
            r"C:\Program Files\Calibre2",
            r"C:\Program Files (x86)\Calibre2",
            "/Applications/calibre.app/Contents/MacOS",
            "/usr/bin",
        ]:
            if (Path(candidate) / ("calibredb.exe" if sys.platform == "win32" else "calibredb")).exists():
                cal_install = Path(candidate)
                break
    calibredb_name = "calibredb.exe" if sys.platform == "win32" else "calibredb"
    calibredb = (cal_install / calibredb_name) if cal_install else _which("calibredb")

    # qpdf
    qpdf_dir = qpdf_install or os.environ.get("QPDF_INSTALL")
    if qpdf_dir:
        qpdf = Path(qpdf_dir) / ("qpdf.exe" if sys.platform == "win32" else "qpdf")
    else:
        qpdf = _which("qpdf")
        if not qpdf and sys.platform == "win32":
            import glob
            matches = glob.glob(r"C:\Program Files\qpdf*\bin\qpdf.exe")
            qpdf = Path(matches[0]) if matches else None

    # ocrmypdf: try PATH, then Python Scripts dir on Windows
    ocrmypdf_path = _which("ocrmypdf")
    if not ocrmypdf_path and sys.platform == "win32":
        scripts_dir = Path(sys.executable).parent / "Scripts"
        candidate = scripts_dir / "ocrmypdf.exe"
        if candidate.exists():
            ocrmypdf_path = candidate

    # tesseract: try PATH, then common Windows install locations
    tess = _which("tesseract")
    if not tess and sys.platform == "win32":
        for candidate in [r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                          r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"]:
            if Path(candidate).exists():
                tess = Path(candidate); break

    # ghostscript: try PATH, then common Windows install locations
    gs = _which("gs") or _which("gswin64c")
    if not gs and sys.platform == "win32":
        import glob
        matches = glob.glob(r"C:\Program Files\gs\*\bin\gswin64c.exe")
        gs = Path(matches[0]) if matches else None

    return ToolPaths(
        calibre_install=Path(cal_install) if cal_install else Path(),
        calibredb=Path(calibredb) if calibredb else None,
        qpdf=Path(qpdf) if qpdf else None,
        ocrmypdf=Path(ocrmypdf_path) if ocrmypdf_path else None,
        tesseract=Path(tess) if tess else None,
        ghostscript=Path(gs) if gs else None,
    )

# ── Calibre interop ─────────────────────────────────────────────────────────

def calibredb_list(
    calibredb: str | Path,
    library: str | Path,
    fields: str = "id,title,authors,tags,formats",
    search: str = "",
    limit: int = 100000,
) -> list[dict]:
    """Return list of book dicts via `calibredb list --for-machine`."""
    cmd = [str(calibredb), "list",
           "--library-path", str(library),
           "--fields", fields,
           "--for-machine", "--limit", str(limit)]
    if search:
        cmd += ["--search", search]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(f"calibredb list failed: rc={r.returncode}\n{r.stderr[:600]}")
    return json.loads(r.stdout)

def calibredb_set_metadata(
    calibredb: str | Path,
    library: str | Path,
    book_id: int,
    fields: dict[str, str],
) -> tuple[bool, str]:
    """Set one or more --field values for a book. Returns (ok, stderr_excerpt)."""
    cmd = [str(calibredb), "set_metadata", "--library-path", str(library)]
    for k, v in fields.items():
        cmd += ["--field", f"{k}:{v}"]
    cmd.append(str(book_id))
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    return r.returncode == 0, (r.stderr or "")[:300]

def find_book_file(calibre_library: str | Path, book_id: int,
                   exts: tuple[str, ...] = (".pdf", ".epub", ".djvu", ".mobi", ".cbr", ".cbz")
                   ) -> Path | None:
    """Walk Calibre's storage to find the first ebook file for a given book id."""
    for root, _, files in os.walk(calibre_library):
        if root.endswith(f"({book_id})"):
            for f in files:
                if f.lower().endswith(exts):
                    return Path(root) / f
            return None
    return None

# ── safe move / copy with rollback awareness ────────────────────────────────

def safe_move(src: str | Path, dst: str | Path) -> tuple[bool, str]:
    """Move src→dst, refusing to overwrite an existing destination."""
    src, dst = Path(src), Path(dst)
    if not src.exists():
        return False, "src missing"
    if dst.exists():
        return False, "dst exists (refusing to overwrite)"
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.move(str(src), str(dst))
        return True, ""
    except OSError as e:
        return False, str(e)[:200]

def safe_copy(src: str | Path, dst: str | Path, overwrite: bool = False) -> tuple[bool, str]:
    src, dst = Path(src), Path(dst)
    if not src.exists():
        return False, "src missing"
    if dst.exists() and not overwrite:
        return False, "dst exists"
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy2(str(src), str(dst))
        return True, ""
    except OSError as e:
        return False, str(e)[:200]

# ── iteration helpers ───────────────────────────────────────────────────────

BOOK_EXTS = {".pdf", ".epub", ".djvu", ".mobi", ".cbr", ".cbz", ".azw", ".azw3"}

def iter_books(source: str | Path,
               skip_top_dirs: set[str] | None = None
               ) -> Iterator[Path]:
    """Walk source and yield ebook file paths, skipping our quarantine subtrees by default."""
    skip = skip_top_dirs or {"_recycle", "_non_books", "_to_review"}
    source = Path(source)
    for root, dirs, files in os.walk(source):
        rel = Path(root).relative_to(source)
        if rel.parts and rel.parts[0].lower() in {s.lower() for s in skip}:
            continue
        for f in files:
            if Path(f).suffix.lower() in BOOK_EXTS:
                yield Path(root) / f

# ── stdout utf-8 helper ─────────────────────────────────────────────────────

def set_utf8_stdout() -> None:
    """Make sys.stdout tolerate Unicode on Windows console."""
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except AttributeError:
            import io
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
