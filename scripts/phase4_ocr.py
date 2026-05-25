#!/usr/bin/env python
"""Phase 4 step 3 — OCR the filtered queue with parallel workers.

For each book in the queue:
  1. Copy from source (likely SMB) to local SSD tmp
  2. Run ocrmypdf locally (much faster than reading/writing over SMB)
  3. Move the original to <source>/_recycle/pre-ocr/<relpath> (backup)
  4. Copy OCR'd version back to source at original path
  5. Append to executed log (resumable: re-runs skip done items)

Configurable parallelism: --workers (concurrent books) × --jobs-per-book (Tesseract
subworkers within each book). For 16 CPU cores: 4×4 or 2×8 work well.

Usage:
  python phase4_ocr.py --queue queue.csv --source LIB --local-tmp D:/ocr_tmp \\
                       --workers 4 --jobs-per-book 4 \\
                       --log-csv exec.csv --fail-csv fail.csv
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

def load_done(log_csv: str) -> set[str]:
    done: set[str] = set()
    if not log_csv or not os.path.exists(log_csv):
        return done
    with open(log_csv, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            done.add(r["relpath"])
    return done

def ocr_one(rel: str, source: Path, local_tmp: Path, backup_root: Path,
            ocrmypdf: str, jobs_per_book: int) -> tuple:
    src_smb = source / rel
    uid = uuid.uuid4().hex[:12]
    local_in = local_tmp / f"in_{uid}.pdf"
    local_out = local_tmp / f"out_{uid}.pdf"
    backup_path = backup_root / rel

    try:
        t = time.time()
        shutil.copy2(str(src_smb), str(local_in))
        copy_in_s = time.time() - t

        t = time.time()
        cmd = [ocrmypdf, "--skip-text", "--optimize", "1",
               "--jobs", str(jobs_per_book), "--output-type", "pdf", "--quiet",
               str(local_in), str(local_out)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        ocr_s = time.time() - t
        # rc 6 = ocrmypdf decided pages already had text — output produced
        if r.returncode not in (0, 6):
            return ("ocr_failed", f"rc={r.returncode} {r.stderr.strip()[:300]}",
                    copy_in_s, ocr_s, 0, 0)
        if not local_out.exists():
            return ("no_output", r.stderr.strip()[:300], copy_in_s, ocr_s, 0, 0)

        t = time.time()
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        if backup_path.exists():
            backup_path.unlink()
        shutil.move(str(src_smb), str(backup_path))
        backup_s = time.time() - t

        t = time.time()
        shutil.copy2(str(local_out), str(src_smb))
        copy_out_s = time.time() - t

        return ("ok", "", copy_in_s, ocr_s, backup_s, copy_out_s)
    finally:
        for p in (local_in, local_out):
            try:
                if p.exists():
                    p.unlink()
            except OSError:
                pass

def process(row, idx, total, source, local_tmp, backup_root, ocrmypdf, jobs,
            log_ok, log_fail):
    rel = row["relpath"]
    size_mb = float(row.get("size_mb", 0) or 0)
    pages = int(row.get("pages", 0) or 0)
    t0 = time.time()
    try:
        status, msg, c_in, ocr_s, bak, c_out = ocr_one(
            rel, source, local_tmp, backup_root, ocrmypdf, jobs)
    except Exception:
        status = "exception"
        msg = traceback.format_exc()[-400:]
        c_in = ocr_s = bak = c_out = 0
    elapsed = time.time() - t0
    marker = "OK" if status == "ok" else "!!"
    with io_lock:
        print(f"[{idx:>3}/{total}] {marker} {status:<12} {size_mb:>6.1f}MB {pages:>4}pg  "
              f"ocr:{ocr_s:>5.1f}s tot:{elapsed:>5.1f}s  {rel[:70]}",
              file=sys.stderr)
        sys.stderr.flush()
        if status == "ok":
            append_log(log_ok,
                       ["relpath", "size_mb", "pages", "elapsed_s", "ts"],
                       {"relpath": rel, "size_mb": row.get("size_mb", ""),
                        "pages": pages, "elapsed_s": f"{elapsed:.1f}",
                        "ts": time.time()})
        elif log_fail:
            append_log(log_fail,
                       ["relpath", "size_mb", "pages", "status", "msg", "ts"],
                       {"relpath": rel, "size_mb": row.get("size_mb", ""),
                        "pages": pages, "status": status, "msg": msg[:300],
                        "ts": time.time()})

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--queue", required=True, help="OCR queue CSV from phase4_filter_queue")
    p.add_argument("--source", required=True, help="Library root")
    p.add_argument("--local-tmp", required=True,
                   help="Local SSD scratch dir for fast OCR I/O (≥5GB free recommended)")
    p.add_argument("--backup-root", default=None,
                   help="Where to back up pre-OCR originals (default: <source>/_recycle/pre-ocr)")
    p.add_argument("--ocrmypdf", default="ocrmypdf",
                   help="ocrmypdf command (full path if not on PATH)")
    p.add_argument("--workers", type=int, default=4, help="Books processed in parallel")
    p.add_argument("--jobs-per-book", type=int, default=4,
                   help="Tesseract subworkers per book")
    p.add_argument("--log-csv", required=True, help="Append-only log of successful OCRs")
    p.add_argument("--fail-csv", default=None, help="Append-only log of failures")
    args = p.parse_args()

    source = Path(args.source)
    local_tmp = Path(args.local_tmp)
    backup_root = Path(args.backup_root) if args.backup_root else source / "_recycle" / "pre-ocr"
    local_tmp.mkdir(parents=True, exist_ok=True)
    backup_root.mkdir(parents=True, exist_ok=True)

    queue = read_csv_rows(args.queue)
    done = load_done(args.log_csv)
    todo = [r for r in queue if r["relpath"] not in done]
    print(f"Queue: {len(queue)}  Done: {len(done)}  To do: {len(todo)}", file=sys.stderr)
    print(f"Workers: {args.workers}×{args.jobs_per_book} = {args.workers * args.jobs_per_book} CPU lanes",
          file=sys.stderr)
    t_start = time.time()

    with ThreadPoolExecutor(max_workers=args.workers) as exe:
        futures = {
            exe.submit(process, row, i + 1 + len(done), len(queue),
                        source, local_tmp, backup_root, args.ocrmypdf,
                        args.jobs_per_book, args.log_csv, args.fail_csv): i
            for i, row in enumerate(todo)
        }
        for fut in as_completed(futures):
            try:
                fut.result()
            except Exception as e:
                with io_lock:
                    print(f"  worker exception: {e}", file=sys.stderr)
    print(f"\nElapsed: {(time.time() - t_start) / 60:.1f} min", file=sys.stderr)

if __name__ == "__main__":
    main()
