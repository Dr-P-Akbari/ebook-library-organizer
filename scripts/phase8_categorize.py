#!/usr/bin/env python
"""Phase 8 — apply hierarchical category tags to all books.

For each book in Calibre, runs the rules in `category_rules.py` to compute
hierarchical tags (using `.` as separator — Calibre's tag browser renders
these as a collapsible tree). Books may end up with multiple tags from
different branches of the taxonomy.

Dry-run writes a CSV proposal. Apply mode rewrites each book's tags via
calibredb set_metadata. The tags field is REPLACED, not appended — existing
flat tags are removed (except those in PRESERVE_TAGS) since hierarchical
tags supersede them.

Usage:
  # Dry-run
  python phase8_categorize.py --calibre-library D:/Calibre --output proposed.csv

  # Apply
  python phase8_categorize.py --calibre-library D:/Calibre --apply --log-csv exec.csv
"""
from __future__ import annotations
import argparse
import csv
import json
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

# Ensure category_rules.py is importable when running from scripts/
sys.path.insert(0, str(Path(__file__).parent))
from category_rules import categorize  # noqa: E402

from common import (append_log, calibredb_list, calibredb_set_metadata,
                    find_tools, set_utf8_stdout, write_csv)


def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--calibre-library", required=True)
    p.add_argument("--calibre-install", help="Override Calibre install dir")
    p.add_argument("--output", default=None,
                   help="Where to write the dry-run proposal CSV (default: ./phase8_proposed.csv)")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--log-csv", default=None)
    args = p.parse_args()

    tools = find_tools(args.calibre_install)
    if not tools.calibredb or not tools.calibredb.exists():
        sys.exit("calibredb not found. Install Calibre or pass --calibre-install.")
    library = Path(args.calibre_library)

    books = calibredb_list(tools.calibredb, library, fields="id,title,authors,tags")
    print(f"Loaded {len(books)} books.", file=sys.stderr)

    proposed = []
    for b in books:
        new_tags, reasons = categorize(b)
        proposed.append({"id": b["id"],
                          "title": (b.get("title", "") or "")[:120],
                          "authors": (b.get("authors", "") or "")[:80],
                          "old_tags": "; ".join(b.get("tags") or []),
                          "new_tags": "; ".join(new_tags),
                          "reasons": "; ".join(reasons)})

    out_path = args.output or "phase8_proposed.csv"
    write_csv(out_path, ["id", "title", "authors", "old_tags", "new_tags", "reasons"],
              proposed)
    print(f"Wrote dry-run: {out_path}")

    tag_counts: Counter = Counter()
    for r in proposed:
        for t in r["new_tags"].split("; "):
            if t:
                tag_counts[t] += 1
    print("\nTop 20 new tags:")
    for tag, n in tag_counts.most_common(20):
        print(f"  {n:>4}  {tag}")
    uncat = [r for r in proposed if "uncategorized" in r["new_tags"]]
    multi = sum(1 for r in proposed if r["new_tags"].count(";") >= 1)
    print(f"\nUncategorized: {len(uncat)}    With multiple tags: {multi}")

    if not args.apply:
        print(f"\nReview {out_path}, edit category_rules.py if needed, then re-run with --apply.")
        return

    if not args.log_csv:
        sys.exit("--apply requires --log-csv")

    print(f"\nApplying tags to {len(books)} books…", file=sys.stderr)
    ok = fail = 0
    for i, r in enumerate(proposed, 1):
        tags = ", ".join([t for t in r["new_tags"].split("; ") if t])
        success, err = calibredb_set_metadata(tools.calibredb, library, int(r["id"]),
                                                {"tags": tags})
        if success:
            ok += 1
        else:
            fail += 1
            print(f"  FAIL id={r['id']}: {err}", file=sys.stderr)
        append_log(args.log_csv, ["id", "tags", "ok", "ts"],
                   {"id": r["id"], "tags": tags, "ok": success, "ts": time.time()})
        if i % 50 == 0:
            print(f"  [{i}/{len(books)}] ok={ok} fail={fail}", file=sys.stderr)
    print(f"\nDone. ok={ok}  fail={fail}", file=sys.stderr)


if __name__ == "__main__":
    main()
