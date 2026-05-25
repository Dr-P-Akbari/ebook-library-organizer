#!/usr/bin/env python
"""Phase 4.5 — re-OCR books that scored badly with aggressive flags.

Aggressive flag set (per book takes 2-3× longer than default):
  --force-ocr           : ignore existing text layer, OCR every page fresh
  --deskew              : straighten tilted scans
  --rotate-pages        : auto-detect and rotate sideways/upside-down pages
  --image-dpi 400       : render at 400 DPI instead of 300
  --optimize 0          : skip optimize step (avoids edge-case failures)
  --language eng        : English-only by default; override with --language

NOT included: --clean (requires the `unpaper` binary, often missing on Windows).
Add it manually via --extra-arg "--clean" if your platform has unpaper.

Source for re-OCR: prefers the pre-OCR backup at `<source>/_recycle/pre-ocr/`
(cleaner — no stale text-layer contamination). Falls back to current SMB file.

Tiers selected from quality report:
  Tier 1 (highest priority): empty_page_ratio >= 0.8 — almost no text
  Tier 2:                    empty_page_ratio 0.5-0.8 — half empty
  Tier 3:                    overall_score < 0.35 with some text — garbage OCR

Usage:
  python phase4_5_reocr.py --quality-report report.csv --source LIB \\
                           --local-tmp D:/ocr_tmp --workers 4 \\
                           --log-csv reocr.csv --fail-csv reocr_fail.csv
"""
from __future__ import annotations
import argparse
import csv
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from common import append_log, read_csv_rows, set_utf8_stdout

io_lock = threading.Lock()

def select_candidates(report_rows: list[dict]) -> list[dict]:
    def f(r, k):
        try:
            return float(r[k])
        except (ValueError, KeyError, TypeError):
            return None
    cands = []
    for r in report_rows:
        epr = f(r, "empty_page_ratio") or 0
        sc = f(r, "overall_score") or 1
        if epr >= 0.8:
            tier = 1
        elif 0.5 <= epr < 0.8:
            tier = 2
        elif sc < 0.35 and epr < 0.5:
            tier = 3
        else:
            continue
        cands.append({**r, "tier": tier})
    return cands

def reocr_one(rel, source, local_tmp, backup_v1_root, backup_v2_root,
              ocrmypdf, jobs, language, extra_args):
    src_smb = source / rel
    backup_v1 = backup_v1_root / rel
    backup_v2 = backup_v2_root / rel
    uid = uuid.uuid4().hex[:12]
    local_in = local_tmp / f"reocr_in_{uid}.pdf"
    local_out = local_tmp / f"reocr_out_{uid}.pdf"

    source_path = backup_v1 if backup_v1.exists() else src_smb
    source_note = "pre_ocr_v1" if backup_v1.exists() else "current"

    try:
        t = time.time()
        shutil.copy2(str(source_path), str(local_in))
        copy_in_s = time.time() - t

        cmd = [ocrmypdf, "--force-ocr", "--deskew", "--rotate-pages",
               "--image-dpi", "400", "--optimize", "0",
               "--jobs", str(jobs), "--output-type", "pdf", "--quiet",
               "--language", language, *extra_args,
               str(local_in), str(local_out)]
        t = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=7200)
        ocr_s = time.time() - t
        if r.returncode not in (0, 6) or not local_out.exists():
            return ("reocr_failed",
                    f"rc={r.returncode} {r.stderr.strip()[:300]}",
                    copy_in_s, ocr_s, 0, 0, source_note)

        # Backup the current (failed) OCR'd version to v2
        t = time.time()
        backup_v2.parent.mkdir(parents=True, exist_ok=True)
        if backup_v2.exists():
            backup_v2.unlink()
        if src_smb.exists():
            shutil.move(str(src_smb), str(backup_v2))
        backup_s = time.time() - t

        t = time.time()
        shutil.copy2(str(local_out), str(src_smb))
        copy_out_s = time.time() - t

        return ("ok", "", copy_in_s, ocr_s, backup_s, copy_out_s, source_note)
    finally:
        for p in (local_in, local_out):
            try:
                if p.exists():
                    p.unlink()
            except OSError:
                pass

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--quality-report", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--local-tmp", required=True)
    p.add_argument("--backup-v1-root", default=None,
                   help="Where Phase 4 placed pre-OCR backups (default: <source>/_recycle/pre-ocr)")
    p.add_argument("--backup-v2-root", default=None,
                   help="Where to place the v1-OCR'd version before replacement "
                        "(default: <source>/_recycle/pre-ocr-v2)")
    p.add_argument("--ocrmypdf", default="ocrmypdf")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--jobs-per-book", type=int, default=4)
    p.add_argument("--language", default="eng",
                   help="Tesseract language code(s), e.g. 'eng' or 'eng+deu'")
    p.add_argument("--extra-arg", action="append", default=[],
                   help="Additional flag to pass to ocrmypdf (e.g. --extra-arg '--clean'). "
                        "May be repeated.")
    p.add_argument("--log-csv", required=True)
    p.add_argument("--fail-csv", default=None)
    args = p.parse_args()

    source = Path(args.source)
    local_tmp = Path(args.local_tmp)
    backup_v1 = Path(args.backup_v1_root) if args.backup_v1_root else source / "_recycle" / "pre-ocr"
    backup_v2 = Path(args.backup_v2_root) if args.backup_v2_root else source / "_recycle" / "pre-ocr-v2"
    local_tmp.mkdir(parents=True, exist_ok=True)
    backup_v2.mkdir(parents=True, exist_ok=True)

    report = read_csv_rows(args.quality_report)
    cands = select_candidates(report)
    done: set[str] = set()
    if os.path.exists(args.log_csv):
        for r in read_csv_rows(args.log_csv):
            done.add(r["relpath"])
    todo = [c for c in cands if c["relpath"] not in done]
    print(f"Candidates: {len(cands)}  Already re-OCR'd: {len(done)}  To do: {len(todo)}",
          file=sys.stderr)
    print(f"Workers: {args.workers}×{args.jobs_per_book} CPU lanes; lang={args.language}; "
          f"extra={args.extra_arg}", file=sys.stderr)

    def proc(row, idx, total):
        rel = row["relpath"]
        size_mb = float(row.get("size_mb", 0) or 0)
        tier = row.get("tier", "?")
        t0 = time.time()
        try:
            status, msg, c_in, ocr_s, bak, c_out, src_note = reocr_one(
                rel, source, local_tmp, backup_v1, backup_v2,
                args.ocrmypdf, args.jobs_per_book, args.language, args.extra_arg)
        except Exception:
            status, msg = "exception", traceback.format_exc()[-400:]
            c_in = ocr_s = bak = c_out = 0
            src_note = "?"
        elapsed = time.time() - t0
        marker = "OK" if status == "ok" else "!!"
        with io_lock:
            print(f"[{idx:>3}/{total}] {marker} tier{tier} {status:<14} "
                  f"{size_mb:>6.1f}MB ocr:{ocr_s:>5.1f}s tot:{elapsed:>5.1f}s  {rel[:70]}",
                  file=sys.stderr)
            if status == "ok":
                append_log(args.log_csv,
                           ["relpath", "size_mb", "tier", "source", "elapsed_s", "ts"],
                           {"relpath": rel, "size_mb": row.get("size_mb", ""),
                            "tier": tier, "source": src_note,
                            "elapsed_s": f"{elapsed:.1f}", "ts": time.time()})
            elif args.fail_csv:
                append_log(args.fail_csv,
                           ["relpath", "size_mb", "tier", "status", "msg", "ts"],
                           {"relpath": rel, "size_mb": row.get("size_mb", ""),
                            "tier": tier, "status": status, "msg": msg[:300],
                            "ts": time.time()})

    t_start = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as exe:
        futs = [exe.submit(proc, row, i + 1, len(todo)) for i, row in enumerate(todo)]
        for fut in as_completed(futs):
            try:
                fut.result()
            except Exception as e:
                with io_lock:
                    print(f"  worker exception: {e}", file=sys.stderr)
    print(f"\nElapsed: {(time.time() - t_start) / 60:.1f} min", file=sys.stderr)

if __name__ == "__main__":
    main()
