#!/usr/bin/env python
"""Phase 4.5 — score OCR quality on every book in the executed log.

For each book sample N evenly-spaced pages, extract text, and score on:
  - dictionary-hit ratio (using a small common-words list)
  - average word length
  - special-char density (`|~^_=<>\\{}[]@#$%&*+`)
  - empty-page ratio
  - text-per-page variance

Weighted score 0..1. Books with overall_score < 0.35 OR empty_page_ratio > 0.5
are good candidates for re-OCR with aggressive flags (see phase4_5_reocr.py).

Usage:
  python phase4_5_quality.py --executed-csv phase4_executed.csv \\
                             --source LIB --output report.csv
"""
from __future__ import annotations
import argparse
import csv
import logging
import os
import re
import statistics
import sys
from pathlib import Path

from common import read_csv_rows, set_utf8_stdout, write_csv

logging.getLogger("pypdf").setLevel(logging.ERROR)

# Small generic word list. Good for English text; for other languages, replace
# with a larger list or use an enchant/nltk dictionary check.
COMMON_WORDS = set("""
a about above after again all am an and any are as at be because been before being
below between both but by can did do does doing down during each few for from had
has have having he her here hers him his how i if in into is it its itself just me
more most my no nor not now of off on once only or other our out over own same she
should so some such than that the their them then there these they this those to
too under until up very was we were what when where which while who whom why with
you your work made make many people place see seem since still such take taken
than thing think three time today two upon used way well went would year years
architecture architectural building urban city design design designed designs
structure structures project projects construction housing material materials
""".split())

WORD_RE = re.compile(r"[A-Za-zÀ-ſ]{2,}")  # latin alphabet incl. diacritics

def score_text(text: str) -> dict:
    tokens = WORD_RE.findall(text or "")
    if not tokens:
        return {"chars": len(text or ""), "tokens": 0, "dict_hits": 0,
                "avg_len": 0, "spec_ratio": 0}
    avg_len = sum(len(t) for t in tokens) / len(tokens)
    dict_hits = sum(1 for t in tokens if t.lower() in COMMON_WORDS) / len(tokens)
    special = sum(1 for c in text if c in "|~^_=<>\\{}[]@#$%&*+")
    return {"chars": len(text), "tokens": len(tokens),
            "dict_hits": dict_hits, "avg_len": avg_len,
            "spec_ratio": special / max(len(text), 1)}

def evaluate_book(path: Path, n_samples: int) -> dict:
    import pypdf
    try:
        r = pypdf.PdfReader(str(path))
    except Exception as e:
        return {"open_error": type(e).__name__}
    n = len(r.pages)
    if n == 0:
        return {"open_error": "no_pages"}
    indices = [int(i * (n - 1) / max(n_samples - 1, 1))
               for i in range(min(n_samples, n))]
    per_page = []
    for i in indices:
        try:
            t = r.pages[i].extract_text() or ""
        except Exception:
            t = ""
        per_page.append(score_text(t))
    chars = [p["chars"] for p in per_page]
    hits = [p["dict_hits"] for p in per_page if p["tokens"] > 0]
    avlen = [p["avg_len"] for p in per_page if p["tokens"] > 0]
    spec = [p["spec_ratio"] for p in per_page]
    empty_ratio = sum(1 for c in chars if c < 30) / len(chars)
    mean_dict = statistics.mean(hits) if hits else 0
    mean_avg_len = statistics.mean(avlen) if avlen else 0
    mean_spec = statistics.mean(spec) if spec else 0
    char_cv = (statistics.stdev(chars) / max(statistics.mean(chars), 1)) if len(chars) > 1 else 0

    s_dict = mean_dict
    s_wlen = max(0, min(1, (mean_avg_len - 3) / 4))
    s_spec = max(0, min(1, 1 - mean_spec * 20))
    s_empty = 1 - empty_ratio
    overall = 0.5 * s_dict + 0.2 * s_wlen + 0.15 * s_spec + 0.15 * s_empty
    return {"open_error": "", "pages": n, "samples": len(per_page),
            "mean_chars_per_page": int(statistics.mean(chars)),
            "empty_page_ratio": f"{empty_ratio:.2f}",
            "dict_hit_ratio": f"{mean_dict:.2f}",
            "avg_word_len": f"{mean_avg_len:.2f}",
            "special_char_ratio": f"{mean_spec:.3f}",
            "char_variance_cv": f"{char_cv:.2f}",
            "overall_score": f"{overall:.3f}"}

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--executed-csv", required=True, help="phase4_executed.csv from Phase 4")
    p.add_argument("--source", required=True, help="Library root")
    p.add_argument("--output", required=True, help="Quality report CSV")
    p.add_argument("--samples", type=int, default=10, help="Pages to sample per book")
    args = p.parse_args()

    source = Path(args.source)
    rows = read_csv_rows(args.executed_csv)
    print(f"Scoring {len(rows)} OCR'd books…", file=sys.stderr)
    results = []
    for i, r in enumerate(rows, 1):
        path = source / r["relpath"]
        stats = evaluate_book(path, args.samples) if path.exists() else {"open_error": "missing"}
        if i % 25 == 0:
            print(f"  scored {i}/{len(rows)}", file=sys.stderr)
        results.append({"relpath": r["relpath"], "size_mb": r.get("size_mb", ""),
                        "ocr_elapsed_s": r.get("elapsed_s", ""), **stats})

    def sort_key(r):
        if r.get("open_error"):
            return (-1, 0)
        return (1, float(r.get("overall_score", 0)))
    results.sort(key=sort_key)
    write_csv(args.output,
              ["relpath", "size_mb", "ocr_elapsed_s", "open_error", "pages",
               "samples", "mean_chars_per_page", "empty_page_ratio",
               "dict_hit_ratio", "avg_word_len", "special_char_ratio",
               "char_variance_cv", "overall_score"],
              results)
    print(f"\nWrote: {args.output}")

    print("\n=== 15 WORST books (candidates for re-OCR) ===")
    for r in results[:15]:
        err = r.get("open_error") or ""
        score = r.get("overall_score", "—")
        print(f"  {score:>5}  dict={r.get('dict_hit_ratio','—'):>5}  "
              f"empty={r.get('empty_page_ratio','—'):>5}  {err:<12}  {r['relpath'][:75]}")

if __name__ == "__main__":
    main()
