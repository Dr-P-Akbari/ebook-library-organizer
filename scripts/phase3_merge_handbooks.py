#!/usr/bin/env python
"""Phase 3 — merge handbook chapter fragments into single PDFs.

Many engineering handbooks ship as one PDF per chapter (e.g. "32666_02.pdf",
"32666_toc.pdf"). This phase finds folders like that and uses qpdf to
concatenate the chapters into a single PDF at the parent folder level, then
moves the chapter folder to `_recycle/handbook_fragments/`.

Chapter ordering: front matter (_fm, _pref, _toc, _how) first, then numbered
chapters, then index (_ind*, _app*).

Usage:
  python phase3_merge_handbooks.py --handbook-base "/path/to/handbooks-parent" \\
                                   --source "/path/to/library-root" \\
                                   [--qpdf "/full/path/to/qpdf"] \\
                                   --apply --log-csv exec.csv

`--source` is the library root (used to place the _recycle folder).
`--handbook-base` is the parent folder where each subfolder is a handbook of chapters.
"""
from __future__ import annotations
import argparse
import csv
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from common import append_log, find_tools, set_utf8_stdout

FRONT_MATTER_KEYS = ("_fm", "_pref", "_how", "_toc")
INDEX_KEYS = ("_ind", "_app")

def order_key(name: str) -> tuple:
    low = name.lower()
    for i, k in enumerate(FRONT_MATTER_KEYS):
        if k in low:
            return (0, i, low)
    for i, k in enumerate(INDEX_KEYS):
        if k in low:
            return (2, i, low)
    return (1, 0, low)

def merge_one(qpdf: Path, folder: Path, output_pdf: Path) -> tuple[str, int]:
    pdfs = sorted([f for f in os.listdir(folder) if f.lower().endswith(".pdf")],
                  key=order_key)
    if not pdfs:
        return ("no_pdfs", 0)
    if output_pdf.exists():
        return ("output_exists", len(pdfs))
    inputs = [str(folder / p) for p in pdfs]
    cmd = [str(qpdf), "--empty", "--pages", *inputs, "--", str(output_pdf)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return ("timeout", len(pdfs))
    # qpdf returns 3 for warnings-only but still produces a valid file
    if r.returncode == 0 or (r.returncode == 3 and output_pdf.exists()
                              and output_pdf.stat().st_size > 1024):
        return ("merged", len(pdfs))
    return (f"qpdf_err_rc={r.returncode}: {r.stderr.strip()[:200]}", len(pdfs))

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--handbook-base", required=True,
                   help="Folder whose immediate subfolders each contain chapter PDFs")
    p.add_argument("--source", required=True, help="Library root (for _recycle placement)")
    p.add_argument("--qpdf", help="Override qpdf binary path")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--log-csv", default=None, help="Where to write executed-merges log")
    args = p.parse_args()

    base = Path(args.handbook_base)
    source = Path(args.source)
    if not base.is_dir():
        sys.exit(f"--handbook-base {base} is not a directory")

    tools = find_tools(qpdf_install=Path(args.qpdf).parent if args.qpdf else None)
    qpdf = Path(args.qpdf) if args.qpdf else tools.qpdf
    if not qpdf or not qpdf.exists():
        sys.exit(f"qpdf binary not found. Pass --qpdf or set QPDF_INSTALL env var. "
                 f"Install: winget install QPDF.QPDF / brew install qpdf / apt install qpdf")
    if args.apply and not args.log_csv:
        sys.exit("--apply requires --log-csv")

    recycle_root = source / "_recycle" / "handbook_fragments"
    handbooks = sorted([d for d in base.iterdir() if d.is_dir()])
    print(f"Found {len(handbooks)} handbook folder(s). apply={args.apply}", file=sys.stderr)

    counts: dict[str, int] = {}
    for i, fld in enumerate(handbooks, 1):
        name = fld.name
        output_pdf = base / (name + ".pdf")
        if not args.apply:
            pdfs = [f for f in os.listdir(fld) if f.lower().endswith(".pdf")]
            print(f"  [{i}/{len(handbooks)}] {name}: would merge {len(pdfs)} PDFs → {output_pdf.name}",
                  file=sys.stderr)
            counts["plan"] = counts.get("plan", 0) + 1
            continue

        t0 = time.time()
        status, n_pages = merge_one(qpdf, fld, output_pdf)
        dt = time.time() - t0
        ok = status == "merged"
        marker = "OK" if ok else "!!"
        print(f"  [{i}/{len(handbooks)}] {marker} {status:<22}  ({n_pages:>3} chapters, {dt:>5.1f}s)  {name}",
              file=sys.stderr)
        counts[status.split(":")[0]] = counts.get(status.split(":")[0], 0) + 1
        if ok:
            dest = recycle_root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                try:
                    shutil.move(str(fld), str(dest))
                except OSError as e:
                    print(f"     warn: could not move folder to recycle: {e}", file=sys.stderr)
            append_log(args.log_csv,
                       ["handbook", "chapters", "output_pdf", "recycled_folder", "ts"],
                       {"handbook": name, "chapters": n_pages,
                        "output_pdf": str(output_pdf.relative_to(source)),
                        "recycled_folder": str(dest.relative_to(source)),
                        "ts": time.time()})
    print(f"\nSummary: {counts}", file=sys.stderr)

if __name__ == "__main__":
    main()
