#!/usr/bin/env python
"""Phase 1 — triage and quarantine non-books.

Walks the source library and identifies files that are NOT ebooks:
  - CAD drawings (.dwg, .eps, .dwf, .ai)
  - Audio (.mp3, .wav)
  - Coursework / Office docs (.ppt, .xls, .doc, etc.)
  - Loose images (.jpg, .png) — UNLESS the folder is a page-scan book
  - Junk OS files (.DS_Store, Thumbs.db)
  - Broken Calibre artefacts at the source root
  - Single-PDF folders that include junk readme/.bak/.nfo files

Each item moves to `<source>/_non_books/<bucket>/` or `<source>/_recycle/`.
Nothing is deleted. Log every move to a CSV for rollback.

Two safety features specific to this script:
  1. Detect "page-scan book folders" — folders where ≥60% of files are
     sequentially-numbered .jpg images. These ARE the book (one image per page).
     Leave them alone — moving the JPGs would destroy the book.
  2. Detect "coherent project archives" — folders mixing CAD + PDFs + Word docs
     that should travel together (e.g., an architect's project package).
     User-configurable list in --whole-folder-moves.

Usage:
  # Dry run
  python phase1_triage.py --source "/path/to/messy/library" --plan-csv plan.csv

  # Apply (after reviewing plan.csv)
  python phase1_triage.py --source "/path/to/messy/library" --plan-csv plan.csv \\
                          --apply --log-csv executed.csv
"""
from __future__ import annotations
import argparse
import os
import re
import sys
import time
from pathlib import Path

from common import append_log, ensure_parent, read_csv_rows, safe_move, set_utf8_stdout, write_csv

# ── classification rules ────────────────────────────────────────────────────

BOOK_EXT = {".pdf", ".epub", ".djvu", ".mobi", ".cbr", ".cbz", ".azw", ".azw3"}
CAD_EXT = {".dwg", ".eps", ".dwf", ".ai"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".flac"}
COURSE_EXT = {".ppt", ".pptx", ".xls", ".xlsx", ".doc", ".docx", ".rtf", ".pps"}
IMG_EXT = {".jpg", ".jpeg", ".png", ".gif", ".tif", ".tiff", ".bmp"}
JUNK_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}

CALIBRE_ARTIFACT_PATTERNS = [
    re.compile(r"^metadata.*\.db$", re.I),
    re.compile(r"^calibre_test_case_sensitivity.*\.txt$", re.I),
    re.compile(r"^metadata_pre_restore\.db$", re.I),
]
CALIBRE_ARTIFACT_DIRS = {".calnotes"}

# Filenames that look opaque enough to deserve manual identification later
OPAQUE_PATTERNS = [
    re.compile(r"^[a-z]?\d{2,6}(_alt|_toc|_[A-Z]\d+)?\.(pdf|djvu|epub)$", re.I),
    re.compile(r"^\d{4,12}\.(pdf|djvu|epub)$", re.I),
    re.compile(r"^[A-Z]{1,3}\d{2,4}(\..*)?\.(pdf|djvu|epub)$"),
]

DEST = {
    "recycle":  "_recycle",
    "cad":      "_non_books/cad",
    "audio":    "_non_books/audio",
    "course":   "_non_books/coursework",
    "image":    "_non_books/images",
    "misc":     "_non_books/misc",
    "projects": "_non_books/projects",
}

# ── page-scan-book detection ────────────────────────────────────────────────

def detect_page_scan_book_folders(source: Path) -> set[str]:
    """Folders where ≥60% of files are images and ≥8 of those are numbered .jpg."""
    pat = re.compile(r"^\d{2,4}$")
    found: set[str] = set()
    for dp, _, fn in os.walk(source):
        if not fn:
            continue
        imgs = [f for f in fn if Path(f).suffix.lower() in IMG_EXT]
        numeric = [f for f in imgs if pat.match(Path(f).stem)]
        if len(imgs) >= 8 and len(imgs) / len(fn) >= 0.6 and len(numeric) >= 8:
            found.add(dp.lower())
    return found

# ── per-file classification ─────────────────────────────────────────────────

def is_amazon_cover_jpg(name: str) -> bool:
    return bool(re.match(r"^\d{9,13}\..*SCLZZZZZZZ.*\.jpe?g$", name, re.I))

def classify(rel_path: str, full_path: Path, page_scan_folders: set[str],
             whole_folder_moves: dict[str, tuple[str, str]]
             ) -> tuple[str | None, str, str]:
    """Return (destination_bucket, new_relpath, reason).

    destination_bucket = DEST key or None or "FLAG_FOR_REVIEW" or "WHOLE_FOLDER".
    """
    rel_lower = rel_path.lower()
    name = Path(rel_path).name
    lower = name.lower()
    ext = Path(rel_path).suffix.lower()

    # Whole-folder move overrides
    for prefix, (dest_subdir, reason) in whole_folder_moves.items():
        if rel_lower == prefix or rel_lower.startswith(prefix + os.sep):
            inner = rel_path[len(prefix):].lstrip(os.sep)
            return ("WHOLE_FOLDER", os.path.join(dest_subdir, inner), reason)

    # Inside a page-scan book folder → keep
    if str(full_path.parent).lower() in page_scan_folders:
        return (None, "", "")

    # Calibre artefacts at root
    parts = rel_path.split(os.sep)
    if len(parts) == 1:
        for pat in CALIBRE_ARTIFACT_PATTERNS:
            if pat.match(name):
                return ("recycle", os.path.join(DEST["recycle"], rel_path),
                        "calibre artefact (broken db / test probe)")

    if lower in JUNK_NAMES:
        return ("recycle", os.path.join(DEST["recycle"], rel_path), "OS junk file")

    if parts and parts[0].lower() in {d.lower() for d in CALIBRE_ARTIFACT_DIRS}:
        return ("recycle", os.path.join(DEST["recycle"], rel_path), "calibre .calnotes")

    if ext in CAD_EXT:
        return ("cad", os.path.join(DEST["cad"], rel_path), f"CAD/illustration ({ext})")
    if ext in AUDIO_EXT:
        return ("audio", os.path.join(DEST["audio"], rel_path), f"audio ({ext})")
    if ext in COURSE_EXT:
        return ("course", os.path.join(DEST["course"], rel_path), f"office doc ({ext})")
    if ext in IMG_EXT:
        if lower == "cover.jpg":
            return (None, "", "")
        if is_amazon_cover_jpg(name):
            return (None, "", "")
        return ("image", os.path.join(DEST["image"], rel_path), f"loose image ({ext})")

    if lower in {"metadata.json", "metadata.opf"}:
        return (None, "", "")

    if ext in BOOK_EXT:
        for pat in OPAQUE_PATTERNS:
            if pat.match(name):
                return ("FLAG_FOR_REVIEW", "", "opaque filename — needs identification")
        return (None, "", "")

    if ext in {".xps", ".htm", ".html", ".nfo", ".log", ".bak", ".opf"}:
        return ("misc", os.path.join(DEST["misc"], rel_path), f"misc ({ext})")

    if ext == ".txt" and len(parts) == 1:
        return ("misc", os.path.join(DEST["misc"], rel_path), "loose .txt at root")

    return (None, "", "")

# ── main planning + apply ───────────────────────────────────────────────────

def plan(source: Path, whole_folder_moves: dict[str, tuple[str, str]]
         ) -> tuple[list[dict], list[dict]]:
    print(f"Scanning {source} for page-scan book folders…", file=sys.stderr)
    page_scan = detect_page_scan_book_folders(source)
    print(f"  detected {len(page_scan)} page-scan book folder(s)", file=sys.stderr)

    rows, review = [], []
    for dp, _, fn in os.walk(source):
        rel_dir = os.path.relpath(dp, source)
        skip_top = {"_recycle", "_non_books", "_to_review"}
        if rel_dir != "." and rel_dir.split(os.sep)[0] in skip_top:
            continue
        for f in fn:
            full = Path(dp) / f
            rel = os.path.relpath(full, source)
            dest, new_rel, reason = classify(rel, full, page_scan, whole_folder_moves)
            if dest is None:
                continue
            try:
                size = full.stat().st_size
            except OSError:
                continue
            if dest == "FLAG_FOR_REVIEW":
                review.append({"current_relpath": rel,
                               "parent_folder": os.path.dirname(rel) or "(root)",
                               "size_bytes": size, "reason": reason})
            else:
                rows.append({"current_relpath": rel, "size_bytes": size,
                             "ext": Path(rel).suffix.lower(),
                             "dest_folder": dest, "new_relpath": new_rel,
                             "reason": reason})
    return rows, review

def apply_plan(source: Path, plan_csv: str, log_csv: str) -> None:
    rows = read_csv_rows(plan_csv)
    print(f"Applying {len(rows)} moves…", file=sys.stderr)
    ok = skip = fail = 0
    for i, row in enumerate(rows, 1):
        src = source / row["current_relpath"]
        dst = source / row["new_relpath"]
        if not src.exists():
            skip += 1
            continue
        success, err = safe_move(src, dst)
        if success:
            ok += 1
            append_log(log_csv, ["src_relpath", "dst_relpath", "reason", "ts"],
                       {"src_relpath": row["current_relpath"],
                        "dst_relpath": row["new_relpath"],
                        "reason": row.get("reason", ""), "ts": time.time()})
        else:
            fail += 1
            print(f"  FAIL {row['current_relpath']}: {err}", file=sys.stderr)
        if i % 100 == 0:
            print(f"  [{i}/{len(rows)}] moved={ok} skipped={skip} failed={fail}", file=sys.stderr)
    print(f"\nDone. moved={ok} skipped={skip} failed={fail}", file=sys.stderr)

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", required=True, help="Path to messy source library")
    p.add_argument("--plan-csv", required=True, help="Where to write/read the plan CSV")
    p.add_argument("--review-csv", default=None,
                   help="Optional path for flagged-opaque-name books CSV (Phase 5b will use this)")
    p.add_argument("--apply", action="store_true",
                   help="Execute the plan. Without this flag, runs dry only.")
    p.add_argument("--log-csv", default=None,
                   help="Where to write executed-moves log (required with --apply)")
    p.add_argument("--whole-folder-move", action="append", default=[],
                   metavar="SRC_REL=DEST_REL",
                   help="Treat a folder as a coherent archive — move entire folder to dest. "
                        "May be specified multiple times.")
    args = p.parse_args()

    source = Path(args.source)
    if not source.is_dir():
        sys.exit(f"--source {source} is not a directory")

    whole_folder_moves: dict[str, tuple[str, str]] = {}
    for spec in args.whole_folder_move:
        if "=" not in spec:
            sys.exit(f"--whole-folder-move expects SRC=DEST, got {spec!r}")
        s, d = spec.split("=", 1)
        whole_folder_moves[s.lower().strip()] = (d.strip(),
                                                 f"whole-folder move (user-specified)")

    if args.apply:
        if not args.log_csv:
            sys.exit("--apply requires --log-csv")
        if not os.path.exists(args.plan_csv):
            sys.exit(f"plan CSV not found: {args.plan_csv}")
        apply_plan(source, args.plan_csv, args.log_csv)
        return

    rows, review = plan(source, whole_folder_moves)
    write_csv(args.plan_csv,
              ["current_relpath", "size_bytes", "ext", "dest_folder", "new_relpath", "reason"],
              rows)
    print(f"\nWrote {len(rows)} planned moves to {args.plan_csv}")
    if args.review_csv:
        write_csv(args.review_csv,
                  ["current_relpath", "parent_folder", "size_bytes", "reason"], review)
        print(f"Wrote {len(review)} opaque-name flagged books to {args.review_csv}")
    print("\nReview the CSV, then re-run with --apply --log-csv ... to execute.")

if __name__ == "__main__":
    main()
