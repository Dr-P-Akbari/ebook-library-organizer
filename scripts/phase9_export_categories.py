#!/usr/bin/env python
"""Phase 9 — copy each book into ONE primary category folder.

Produces a parallel folder tree where every book appears in exactly one place,
filed under its most-specific hierarchical tag. The user can browse this tree
with any file manager — no Calibre app required to read books.

Primary-tag selection per book:
  1. Drop `_needs-review` from candidates (not a category, just a flag)
  2. Drop `uncategorized` unless it's the only remaining tag
  3. Pick the tag with the LONGEST hierarchical path (most specific)
  4. Tie-breaker: alphabetical

Filenames inside category folders: "<Author> - <Title>.<ext>".

This is COPIES, not symlinks/hardlinks. Why: hardlinks don't cross volumes
(your NAS is on a different volume from your local SSD); symlinks across SMB
shares are unreliable on Windows. Copies are bulletproof.

Usage:
  python phase9_export_categories.py --calibre-library D:/Calibre \\
                                      --output-root //NAS/share/Library
"""
from __future__ import annotations
import argparse
import os
import shutil
import sys
import time
from pathlib import Path

from common import (calibredb_list, find_book_file, find_tools,
                    sanitize_filename, set_utf8_stdout)

def pick_primary_tag(tags: list[str]) -> str:
    if not tags:
        return "uncategorized"
    cands = [t for t in tags if t != "_needs-review"]
    if not cands:
        return "uncategorized"
    non_uncat = [t for t in cands if t != "uncategorized"]
    if non_uncat:
        cands = non_uncat
    cands.sort(key=lambda t: (-len(t.split(".")), t))
    return cands[0]

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--calibre-library", required=True)
    p.add_argument("--calibre-install", help="Override Calibre install dir")
    p.add_argument("--output-root", required=True,
                   help="Where to build the category-folder tree")
    p.add_argument("--dry-run", action="store_true",
                   help="Print what would be copied without copying")
    args = p.parse_args()

    tools = find_tools(args.calibre_install)
    if not tools.calibredb or not tools.calibredb.exists():
        sys.exit("calibredb not found.")

    library = Path(args.calibre_library)
    root = Path(args.output_root)
    if not args.dry_run:
        root.mkdir(parents=True, exist_ok=True)

    books = calibredb_list(tools.calibredb, library,
                           fields="id,title,authors,tags")
    print(f"Library: {len(books)} books. Target: {root}", file=sys.stderr)

    t0 = time.time()
    ok = skip = fail = 0
    total_bytes = 0
    for i, b in enumerate(books, 1):
        bid = b["id"]
        src = find_book_file(library, bid)
        if not src:
            skip += 1
            continue
        title = sanitize_filename(b.get("title") or "untitled", 70)
        authors = sanitize_filename(b.get("authors") or "Unknown", 50)
        ext = src.suffix
        name = sanitize_filename(f"{authors} - {title}", 180) + ext
        primary_tag = pick_primary_tag(b.get("tags") or [])
        dst_folder = root.joinpath(*primary_tag.split("."))
        dst = dst_folder / name

        if args.dry_run:
            print(f"  [{i}/{len(books)}] {primary_tag}/{name}")
            ok += 1; continue

        dst_folder.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            skip += 1; continue
        try:
            shutil.copy2(str(src), str(dst))
            ok += 1
            total_bytes += src.stat().st_size
        except Exception as e:
            fail += 1
            print(f"  fail id={bid}: {e}", file=sys.stderr)
        if i % 50 == 0:
            mb = total_bytes / 1024 / 1024
            elapsed = (time.time() - t0) / 60
            print(f"[{i}/{len(books)}] copied={ok} skipped={skip} failed={fail}  "
                  f"{mb:.0f} MB ({elapsed:.1f} min)", file=sys.stderr)

    elapsed = (time.time() - t0) / 60
    print(f"\nDone. copied={ok}  skipped={skip}  failed={fail}", file=sys.stderr)
    print(f"Total bytes: {total_bytes / 1024 / 1024 / 1024:.2f} GB", file=sys.stderr)
    print(f"Elapsed: {elapsed:.1f} min", file=sys.stderr)

if __name__ == "__main__":
    main()
