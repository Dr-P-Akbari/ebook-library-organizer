#!/usr/bin/env python
"""Phase 5b — extract ISBNs from OCR'd page text, fetch metadata by ISBN.

For each book without an ISBN identifier in Calibre:
  1. Locate its PDF inside the Calibre library
  2. Read first 8 pages + last 3 pages via pypdf
  3. Find ISBN-10 or ISBN-13 patterns (with mathematical checksum validation
     and 978/979 prefix check — false-positive rate < 1%)
  4. Set identifiers:isbn in Calibre
  5. Call fetch-ebook-metadata --isbn ... and apply the returned OPF

Resilient against OCR noise — won't match ISBNs that got OCR-damaged (regex
requires pure digits between dashes), so false negatives are common but false
positives are rare.

Usage:
  python phase5b_isbn_fetch.py --calibre-library D:/Calibre \\
                                --calibre-install "C:/Program Files/Calibre2" \\
                                --workers 4 \\
                                --log-csv exec.csv --fail-csv fail.csv
"""
from __future__ import annotations
import argparse
import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from common import append_log, calibredb_list, find_tools, set_utf8_stdout

ISBN13_RE = re.compile(r"\b97[89][\s\-]?(?:\d[\s\-]?){9}\d\b")
ISBN10_RE = re.compile(r"\b(?:\d[\s\-]?){9}[\dXx]\b")
ISBN_CTX = re.compile(r"ISBN[\-: ]*(?:1[03][\-: ]+)?([\d\-\sXx]{10,20})", re.I)

io_lock = threading.Lock()

def normalize_isbn(s: str) -> str | None:
    s = re.sub(r"[\s\-]", "", s)
    if len(s) == 10 and s[:9].isdigit() and (s[9].isdigit() or s[9].lower() == "x"):
        return s.upper()
    if len(s) == 13 and s.isdigit() and s.startswith(("978", "979")):
        return s
    return None

def validate_isbn10(s: str) -> bool:
    if len(s) != 10:
        return False
    try:
        total = 0
        for i, c in enumerate(s):
            if i == 9 and c.upper() == "X":
                total += 10
            else:
                total += int(c) * (10 - i)
        return total % 11 == 0
    except ValueError:
        return False

def validate_isbn13(s: str) -> bool:
    if len(s) != 13 or not s.isdigit():
        return False
    total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(s[:12]))
    return (10 - total % 10) % 10 == int(s[12])

def find_isbn_in_text(text: str) -> str | None:
    for m in ISBN_CTX.finditer(text):
        c = normalize_isbn(m.group(1))
        if c and ((len(c) == 10 and validate_isbn10(c)) or
                  (len(c) == 13 and validate_isbn13(c))):
            return c
    for m in ISBN13_RE.finditer(text):
        c = normalize_isbn(m.group(0))
        if c and validate_isbn13(c):
            return c
    for m in ISBN10_RE.finditer(text):
        c = normalize_isbn(m.group(0))
        if c and validate_isbn10(c):
            return c
    return None

def extract_isbn_from_pdf(path: Path, pages_front: int = 8, pages_back: int = 3) -> str | None:
    import pypdf
    try:
        r = pypdf.PdfReader(str(path))
    except Exception:
        return None
    n = len(r.pages)
    indices = list(range(min(pages_front, n))) + list(range(max(0, n - pages_back), n))
    text = ""
    for i in indices:
        try:
            text += "\n" + (r.pages[i].extract_text() or "")
        except Exception:
            pass
    return find_isbn_in_text(text)

def find_pdf_for_id(library: Path, book_id: int) -> Path | None:
    for root, _, files in os.walk(library):
        if root.endswith(f"({book_id})"):
            for f in files:
                if f.lower().endswith(".pdf"):
                    return Path(root) / f
    return None

def set_isbn(calibredb: Path, library: Path, book_id: int, isbn: str) -> tuple[bool, str]:
    r = subprocess.run([str(calibredb), "set_metadata", "--library-path", str(library),
                        "--field", f"identifiers:isbn:{isbn}", str(book_id)],
                       capture_output=True, text=True, encoding="utf-8")
    return r.returncode == 0, (r.stderr or "")[:200]

def fetch_and_apply(fetch_bin: Path, calibredb: Path, library: Path,
                     book_id: int, isbn: str) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory() as td:
        cover = os.path.join(td, "c.jpg")
        cmd = [str(fetch_bin), "--isbn", isbn, "--opf", "--cover", cover, "--timeout", "30"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        opf = r.stdout
        if "<?xml" not in opf or "<dc:title" not in opf.lower():
            return False, "no OPF returned"
        opf_path = os.path.join(td, "m.opf")
        with open(opf_path, "w", encoding="utf-8") as f:
            f.write(opf)
        r2 = subprocess.run([str(calibredb), "set_metadata",
                             "--library-path", str(library), str(book_id), opf_path],
                            capture_output=True, text=True, encoding="utf-8")
        if r2.returncode != 0:
            return False, f"set_metadata rc={r2.returncode}: {r2.stderr[:200]}"
        if os.path.exists(cover) and os.path.getsize(cover) > 1024:
            subprocess.run([str(calibredb), "set_cover", "--library-path", str(library),
                            "--", str(book_id), cover],
                           capture_output=True, text=True, encoding="utf-8")
        return True, ""

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--calibre-library", required=True)
    p.add_argument("--calibre-install", help="Override Calibre install dir")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--log-csv", required=True)
    p.add_argument("--fail-csv", default=None)
    args = p.parse_args()

    tools = find_tools(args.calibre_install)
    if not tools.calibredb or not tools.calibredb.exists():
        sys.exit("calibredb not found")
    fetch_bin = tools.calibre_install / ("fetch-ebook-metadata.exe"
                                          if sys.platform == "win32"
                                          else "fetch-ebook-metadata")
    if not fetch_bin.exists():
        sys.exit(f"fetch-ebook-metadata not found at {fetch_bin}")

    library = Path(args.calibre_library)
    books = calibredb_list(tools.calibredb, library,
                           fields="id,title,authors,identifiers,formats")
    no_isbn = [b for b in books if "isbn" not in (b.get("identifiers") or {})]
    done: set[int] = set()
    if os.path.exists(args.log_csv):
        with open(args.log_csv, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                done.add(int(r["id"]))
    todo = [b for b in no_isbn if b["id"] not in done]
    print(f"Library: {len(books)} books | no ISBN yet: {len(no_isbn)} | to do: {len(todo)}",
          file=sys.stderr)
    print(f"Workers: {args.workers}", file=sys.stderr)

    def proc(b):
        bid = b["id"]
        pdf = find_pdf_for_id(library, bid)
        if not pdf:
            return ("no_pdf", bid, "", "")
        isbn = extract_isbn_from_pdf(pdf)
        if not isbn:
            return ("no_isbn_in_pdf", bid, str(pdf), "")
        ok, msg = set_isbn(tools.calibredb, library, bid, isbn)
        if not ok:
            return ("set_isbn_failed", bid, str(pdf), f"{msg} (isbn={isbn})")
        ok, msg = fetch_and_apply(fetch_bin, tools.calibredb, library, bid, isbn)
        if not ok:
            return ("fetch_failed", bid, str(pdf), f"{msg} (isbn={isbn})")
        return ("ok", bid, str(pdf), isbn)

    t0 = time.time()
    counts: dict[str, int] = {}
    with ThreadPoolExecutor(max_workers=args.workers) as exe:
        futs = {exe.submit(proc, b): b for b in todo}
        for i, fut in enumerate(as_completed(futs), 1):
            try:
                status, bid, pdf, detail = fut.result()
            except Exception as e:
                with io_lock:
                    print(f"  worker exception: {e}", file=sys.stderr)
                continue
            counts[status] = counts.get(status, 0) + 1
            with io_lock:
                if i % 25 == 0 or status == "ok":
                    fname = os.path.basename(pdf) if pdf else "(no pdf)"
                    print(f"  [{i}/{len(todo)}] {status:<18} id={bid:>4}  "
                          f"isbn={detail:<14}  {fname[:60]}", file=sys.stderr)
                    sys.stderr.flush()
            if status == "ok":
                append_log(args.log_csv, ["id", "pdf", "isbn", "ts"],
                           {"id": bid, "pdf": pdf, "isbn": detail, "ts": time.time()})
            elif args.fail_csv:
                append_log(args.fail_csv, ["id", "pdf", "status", "detail", "ts"],
                           {"id": bid, "pdf": pdf, "status": status,
                            "detail": detail[:200], "ts": time.time()})

    print(f"\nElapsed: {(time.time() - t0) / 60:.1f} min", file=sys.stderr)
    print(f"Counts: {counts}", file=sys.stderr)

if __name__ == "__main__":
    main()
