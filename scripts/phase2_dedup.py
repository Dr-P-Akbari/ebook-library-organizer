#!/usr/bin/env python
"""Phase 2 — content-hash deduplication.

Two-stage:
  1. Group all book files by exact byte size (cheap)
  2. SHA-1 hash only files in size-collision groups
  3. Pick a winner per content-hash group, quarantine losers to
     `<source>/_recycle/duplicates/<original-path>/`

Winner selection (lower score wins):
  - Penalty if file is inside a known junk folder (configurable)
  - Penalty for filenames containing rip-site tags ("nebks.com", "_alt", etc.)
  - Penalty for mostly-numeric filenames
  - Bonus for filenames matching "Author - Title" or "(year)" patterns
  - Tie-break by shorter folder depth, then alphabetical

Usage:
  python phase2_dedup.py --source PATH --plan-csv plan.csv [--summary-csv s.csv]
  python phase2_dedup.py --source PATH --plan-csv plan.csv --apply --log-csv exec.csv
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

from common import (BOOK_EXTS, append_log, read_csv_rows, safe_move,
                    set_utf8_stdout, write_csv)

# ── scoring ─────────────────────────────────────────────────────────────────

DEFAULT_PENALTY_FOLDERS = {
    "reading now", "newneedcategorize", "convertedebook",
    "200 architecture books", "61 architectural ebooks - (malestrom)",
}
BAD_NAME_PATTERNS = [
    re.compile(p, re.I) for p in [
        r"nebks\.com", r"netbks\.com", r"bookfi", r"b-ok\.org", r"libgen",
        r"_alt\.", r"malestrom", r"^\d{6,}[^a-z]", r"^\[?architecture ebook\]?",
    ]
]
GOOD_NAME_PATTERNS = [
    re.compile(p) for p in [r"-[A-Z]", r"\(\d{4}\)", r" - "]
]

def name_quality_score(name: str) -> int:
    """Lower = better."""
    bad = sum(1 for p in BAD_NAME_PATTERNS if p.search(name))
    good = sum(1 for p in GOOD_NAME_PATTERNS if p.search(name))
    stem = os.path.splitext(name)[0]
    digit_ratio = sum(c.isdigit() for c in stem) / max(len(stem), 1)
    if digit_ratio > 0.5:
        bad += 2
    return bad - good

def winner_score(rel: str, penalty_folders: set[str]) -> tuple:
    parts = rel.lower().split(os.sep)
    in_penalty = any(p in penalty_folders for p in parts)
    return (1 if in_penalty else 0, name_quality_score(os.path.basename(rel)),
            len(parts), rel.lower())

# ── hashing ─────────────────────────────────────────────────────────────────

def sha1_file(path: Path, chunk: int = 1024 * 1024) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()

# ── planning ────────────────────────────────────────────────────────────────

SKIP_PREFIXES = {"_recycle", "_non_books", "_to_review"}

def plan(source: Path, penalty_folders: set[str]) -> tuple[list[dict], list[dict]]:
    print(f"Stage 1: walking {source} and grouping by file size…", file=sys.stderr)
    by_size: dict[int, list[Path]] = defaultdict(list)
    total = 0
    for dp, _, fn in os.walk(source):
        rel = os.path.relpath(dp, source)
        if rel != "." and rel.split(os.sep)[0] in SKIP_PREFIXES:
            continue
        for f in fn:
            if Path(f).suffix.lower() in BOOK_EXTS:
                full = Path(dp) / f
                try:
                    by_size[full.stat().st_size].append(full)
                    total += 1
                except OSError:
                    pass
    print(f"  {total} files in {len(by_size):,} size buckets", file=sys.stderr)

    cands = {sz: ps for sz, ps in by_size.items() if len(ps) > 1}
    n_to_hash = sum(len(v) for v in cands.values())
    print(f"Stage 2: hashing {n_to_hash} files in {len(cands)} size-collision groups…", file=sys.stderr)
    by_hash: dict[str, list[Path]] = defaultdict(list)
    done = 0
    for paths in cands.values():
        for p in paths:
            try:
                by_hash[sha1_file(p)].append(p)
            except Exception as e:
                print(f"  hash fail: {p} ({e})", file=sys.stderr)
            done += 1
            if done % 50 == 0:
                print(f"  hashed {done}/{n_to_hash}", file=sys.stderr)

    print("Stage 3: picking winners…", file=sys.stderr)
    moves, summary = [], []
    for h, paths in by_hash.items():
        if len(paths) < 2:
            continue
        rels = [str(p.relative_to(source)) for p in paths]
        ranked = sorted(rels, key=lambda r: winner_score(r, penalty_folders))
        winner, losers = ranked[0], ranked[1:]
        size_mb = paths[0].stat().st_size / (1024 * 1024)
        summary.append({"sha1": h, "size_mb": f"{size_mb:.2f}",
                        "n_copies": len(rels), "winner": winner,
                        "losers": "  |  ".join(losers)})
        for loser in losers:
            moves.append({"current_relpath": loser,
                          "size_bytes": (source / loser).stat().st_size,
                          "sha1": h, "winner_kept": winner,
                          "new_relpath": os.path.join("_recycle", "duplicates", loser)})
    return moves, summary

def apply_plan(source: Path, plan_csv: str, log_csv: str) -> None:
    rows = read_csv_rows(plan_csv)
    print(f"Applying {len(rows)} moves…", file=sys.stderr)
    ok = skip = fail = 0
    for i, row in enumerate(rows, 1):
        src = source / row["current_relpath"]
        dst = source / row["new_relpath"]
        if not src.exists():
            skip += 1; continue
        success, err = safe_move(src, dst)
        if success:
            ok += 1
            append_log(log_csv,
                       ["src_relpath", "dst_relpath", "sha1", "ts"],
                       {"src_relpath": row["current_relpath"],
                        "dst_relpath": row["new_relpath"],
                        "sha1": row.get("sha1", ""), "ts": time.time()})
        else:
            fail += 1
            print(f"  FAIL {row['current_relpath']}: {err}", file=sys.stderr)
        if i % 25 == 0:
            print(f"  [{i}/{len(rows)}] moved={ok} skipped={skip} failed={fail}", file=sys.stderr)
    print(f"\nDone. moved={ok} skipped={skip} failed={fail}", file=sys.stderr)

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", required=True)
    p.add_argument("--plan-csv", required=True)
    p.add_argument("--summary-csv", default=None)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--log-csv", default=None)
    p.add_argument("--penalty-folder", action="append", default=[],
                   help="Additional folder name (lowercase) to penalize during winner selection. "
                        "May be repeated. Defaults include 'reading now', 'newneedcategorize', etc.")
    args = p.parse_args()

    source = Path(args.source)
    if not source.is_dir():
        sys.exit(f"--source {source} is not a directory")
    penalty = set(DEFAULT_PENALTY_FOLDERS) | {x.lower() for x in args.penalty_folder}

    if args.apply:
        if not args.log_csv:
            sys.exit("--apply requires --log-csv")
        apply_plan(source, args.plan_csv, args.log_csv); return

    moves, summary = plan(source, penalty)
    write_csv(args.plan_csv,
              ["current_relpath", "size_bytes", "sha1", "winner_kept", "new_relpath"], moves)
    print(f"\nWrote {len(moves)} loser moves to {args.plan_csv}")
    if args.summary_csv:
        write_csv(args.summary_csv,
                  ["sha1", "size_mb", "n_copies", "winner", "losers"], summary)
        print(f"Wrote {len(summary)} duplicate groups to {args.summary_csv}")
    waste_mb = sum(int(m["size_bytes"]) for m in moves) / (1024 * 1024)
    print(f"Disk space recoverable: {waste_mb:,.1f} MB")

if __name__ == "__main__":
    main()
