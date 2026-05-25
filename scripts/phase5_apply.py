#!/usr/bin/env python
"""Phase 5 step 2 — bulk-import books to a Calibre library with tags.

For efficiency, groups books by identical tag-set and runs one `calibredb add`
call per group with `--tags "..."`. Calibre's library lives on a local SSD
(NOT on SMB — case-sensitivity bugs). Sync back to NAS later via Phase 9.

The first add to a non-existent library path will fail; we pre-initialise by
running `calibredb list` once which creates the library db.

Usage:
  python phase5_apply.py --plan plan.csv --source LIB --calibre-library D:/Calibre \\
                          [--apply --log-csv exec.csv]
"""
from __future__ import annotations
import argparse
import csv
import os
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

from common import append_log, find_tools, read_csv_rows, set_utf8_stdout

def ensure_library(calibredb: Path, library: Path) -> bool:
    """Create the Calibre library at `library` if it doesn't exist. Returns True if newly created."""
    library.parent.mkdir(parents=True, exist_ok=True)
    if (library / "metadata.db").exists():
        return False
    r = subprocess.run([str(calibredb), "list", "--library-path", str(library),
                        "--limit", "1"],
                       capture_output=True, text=True)
    if (library / "metadata.db").exists():
        return True
    print(f"Failed to create library: rc={r.returncode}\n{r.stderr[:600]}", file=sys.stderr)
    sys.exit(1)

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", required=True, help="CSV from phase5_plan.py")
    p.add_argument("--source", required=True, help="Library root (where source files live)")
    p.add_argument("--calibre-library", required=True,
                   help="Path for the NEW Calibre library (will be created)")
    p.add_argument("--calibre-install", help="Override Calibre install dir")
    p.add_argument("--chunk-size", type=int, default=50,
                   help="Books per calibredb add call (avoid command-line length limits)")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--log-csv", default=None)
    args = p.parse_args()

    tools = find_tools(args.calibre_install)
    if not tools.calibredb or not tools.calibredb.exists():
        sys.exit("calibredb not found. Pass --calibre-install or install Calibre.")
    if args.apply and not args.log_csv:
        sys.exit("--apply requires --log-csv")

    source = Path(args.source)
    library = Path(args.calibre_library)

    plan = read_csv_rows(args.plan)
    groups: dict[str, list[str]] = defaultdict(list)
    for r in plan:
        groups[r["tags"]].append(r["relpath"])

    print(f"Plan: {len(plan)} books in {len(groups)} unique tag-groups.")
    print(f"Library target: {library}    apply: {args.apply}")
    if args.apply:
        if ensure_library(tools.calibredb, library):
            print(f"Created new Calibre library at {library}")

    sorted_groups = sorted(groups.items(), key=lambda kv: -len(kv[1]))
    total = 0
    for tag_str, rel_list in sorted_groups:
        existing = [str(source / r) for r in rel_list if (source / r).exists()]
        missing = len(rel_list) - len(existing)
        marker = " ".join([f"({missing} missing)"] if missing else [])
        print(f"\n[{tag_str or '(no tags)'}]  {len(existing)} books {marker}")
        if not existing:
            continue
        if not args.apply:
            total += len(existing)
            continue
        for i in range(0, len(existing), args.chunk_size):
            batch = existing[i:i + args.chunk_size]
            cmd = [str(tools.calibredb), "add", "--library-path", str(library)]
            if tag_str:
                cmd += ["--tags", tag_str]
            cmd += batch
            t0 = time.time()
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
            dt = time.time() - t0
            ok = r.returncode == 0
            print(f"   batch {i // args.chunk_size + 1}: {len(batch)} books in {dt:.1f}s "
                  f"rc={r.returncode}")
            if not ok:
                print(f"     STDERR: {r.stderr[:400]}")
            else:
                total += len(batch)
            append_log(args.log_csv,
                       ["tags", "n", "elapsed_s", "rc", "ts"],
                       {"tags": tag_str, "n": len(batch),
                        "elapsed_s": f"{dt:.1f}", "rc": r.returncode,
                        "ts": time.time()})

    print(f"\nTotal imported (or planned): {total}")
    if args.apply:
        print(f"\nNext: open Calibre, point at {library}, select all, run\n"
              f"  Edit metadata → Download metadata and covers\n"
              f"to populate titles, authors, ISBNs, covers, summaries.")

if __name__ == "__main__":
    main()
