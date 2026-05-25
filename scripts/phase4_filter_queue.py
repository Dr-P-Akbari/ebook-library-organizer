#!/usr/bin/env python
"""Phase 4 step 2 — filter the OCR queue.

Optional intermediate step. Excludes books that are unlikely to benefit from OCR:
  - Image-heavy magazines (Architectural Record, El Croquis, Domus, etc.)
  - PDFs with very few pages (likely fragments)
  - Opaque short filenames (`ka.pdf`, `yee.pdf`)

Default rules are tuned for an architecture/urban-design library. Override or
add via repeated --skip-folder and --skip-name-pattern flags.

Usage:
  python phase4_filter_queue.py --input queue.csv --output-queue ocr.csv \\
                                --output-skipped skipped.csv
"""
from __future__ import annotations
import argparse
import csv
import os
import re
import sys

from common import read_csv_rows, set_utf8_stdout, write_csv

DEFAULT_SKIP_FOLDERS = [
    "Magazines/Architectural Record",
    "Magazines/El Croquis",
    "Magazines/Detail Annual",
    "Magazines/Architecture Now",
    "Magazines",
]
DEFAULT_SKIP_NAME_REGEXES = [
    r"^Domus\b", r"Architectural[ _-]Record", r"Architectural[ _]Design[ _-]",
    r"Style[ +-]Century", r"^Form\s+\d{6}", r"Canadian[ +-]Architect",
    r"Building[ +-]Innovations", r"Ultimate[ +-]Home[ +-]Design",
    r"More[ +-]Space[ +-]Magazine", r"^UME\b", r"Future[ +-]Maison",
    r"Design[ +-]Quarterly", r"Architecture[ +-]Now\b",
]
OPAQUE_STEM = re.compile(r"^([a-z]{1,4}|\d{1,5})$", re.I)

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", required=True, help="Input CSV from phase4_ocr_scan")
    p.add_argument("--output-queue", required=True, help="Filtered OCR queue")
    p.add_argument("--output-skipped", required=True, help="Skipped books + reasons")
    p.add_argument("--min-pages", type=int, default=5)
    p.add_argument("--skip-folder", action="append", default=[])
    p.add_argument("--skip-name-pattern", action="append", default=[])
    args = p.parse_args()

    skip_folders = list(DEFAULT_SKIP_FOLDERS) + args.skip_folder
    skip_name_patterns = [re.compile(p, re.I) for p in
                          DEFAULT_SKIP_NAME_REGEXES + args.skip_name_pattern]

    def classify(row):
        rel = row["relpath"]
        name = os.path.basename(rel)
        stem = os.path.splitext(name)[0]
        try:
            pages = int(row["pages"])
        except (ValueError, KeyError):
            pages = 0
        if pages < args.min_pages:
            return ("skip", f"too-few-pages ({pages} < {args.min_pages})")
        if OPAQUE_STEM.match(stem):
            return ("skip", "opaque short filename")
        for sf in skip_folders:
            sf_lower = sf.lower().replace("\\", "/")
            rel_lower = rel.lower().replace("\\", "/")
            if rel_lower.startswith(sf_lower + "/"):
                return ("skip", f"in skip folder: {sf}")
        for pat in skip_name_patterns:
            if pat.search(name):
                return ("skip", f"name pattern: {pat.pattern}")
        return ("queue", "")

    rows = read_csv_rows(args.input)
    queue, skipped = [], []
    for r in rows:
        decision, reason = classify(r)
        if decision == "queue":
            queue.append(r)
        else:
            skipped.append({**r, "skip_reason": reason})

    write_csv(args.output_queue,
              ["relpath", "size_mb", "pages", "sampled_chars", "status"], queue)
    write_csv(args.output_skipped,
              ["relpath", "size_mb", "pages", "sampled_chars", "status", "skip_reason"],
              skipped)

    q_mb = sum(float(r["size_mb"]) for r in queue) / 1024
    s_mb = sum(float(r["size_mb"]) for r in skipped) / 1024
    print(f"QUEUE   : {len(queue)} books, {q_mb:.2f} GB")
    print(f"SKIPPED : {len(skipped)} books, {s_mb:.2f} GB")

if __name__ == "__main__":
    main()
