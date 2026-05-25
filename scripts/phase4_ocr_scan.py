#!/usr/bin/env python
"""Phase 4 step 1 — identify PDFs that need OCR.

For every PDF in the source library, sample the first N pages and count
extracted text characters. If below threshold, mark as needs_ocr.

Usage:
  python phase4_ocr_scan.py --source PATH --output queue.csv [--min-chars 200]
"""
from __future__ import annotations
import argparse
import csv
import logging
import os
import sys
from pathlib import Path

from common import set_utf8_stdout, write_csv

logging.getLogger("pypdf").setLevel(logging.ERROR)

def needs_ocr(path: Path, sample_pages: int, min_chars: int):
    import pypdf
    try:
        r = pypdf.PdfReader(str(path))
    except Exception as e:
        return (f"err:{type(e).__name__}", 0, 0)
    n = len(r.pages)
    if n == 0:
        return ("empty_pdf", 0, 0)
    sampled = ""
    for i in range(min(sample_pages, n)):
        try:
            sampled += r.pages[i].extract_text() or ""
        except Exception:
            pass
    chars = len("".join(sampled.split()))
    return (("needs_ocr" if chars < min_chars else "has_text"), n, chars)

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", required=True, help="Library root")
    p.add_argument("--output", required=True, help="CSV of OCR candidates")
    p.add_argument("--sample-pages", type=int, default=5)
    p.add_argument("--min-chars", type=int, default=200)
    p.add_argument("--skip-top", action="append", default=["_recycle", "_non_books", "_to_review"])
    args = p.parse_args()

    source = Path(args.source)
    if not source.is_dir():
        sys.exit(f"--source {source} is not a directory")
    skip = {s.lower() for s in args.skip_top}

    needed, skipped, errors = [], [], []
    total = 0
    for root, _, files in os.walk(source):
        rel = os.path.relpath(root, source)
        if rel != "." and rel.split(os.sep)[0].lower() in skip:
            continue
        for f in files:
            if not f.lower().endswith(".pdf"):
                continue
            full = Path(root) / f
            total += 1
            if total % 100 == 0:
                print(f"  scanned {total} (last: {f[:60]})", file=sys.stderr)
            try:
                size = full.stat().st_size
            except OSError:
                continue
            status, pages, chars = needs_ocr(full, args.sample_pages, args.min_chars)
            row = {"relpath": str(full.relative_to(source)),
                   "size_mb": f"{size / 1024 / 1024:.2f}",
                   "pages": pages, "sampled_chars": chars, "status": status}
            if status == "needs_ocr":
                needed.append(row)
            elif status == "has_text":
                skipped.append(row)
            else:
                errors.append(row)

    write_csv(args.output,
              ["relpath", "size_mb", "pages", "sampled_chars", "status"], needed)
    total_mb = sum(float(r["size_mb"]) for r in needed)
    print(f"\nScanned: {total} | has_text: {len(skipped)} | "
          f"needs_ocr: {len(needed)} ({total_mb:,.0f} MB) | errors: {len(errors)}")
    print(f"Wrote: {args.output}")
    if errors:
        print(f"\nFirst {min(5, len(errors))} files with read errors (may also need OCR or repair):")
        for r in errors[:5]:
            print(f"  {r['status']}  {r['relpath']}")

if __name__ == "__main__":
    main()
