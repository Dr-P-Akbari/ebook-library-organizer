# Example run

Walkthrough of running the full pipeline on a hypothetical messy library at `\\NAS\share\my-books\`. Substitute your own paths.

## Setup

```bash
# Working directory for plans + logs (anywhere convenient)
mkdir ~/ebook-cleanup && cd ~/ebook-cleanup
mkdir plan logs
```

## Phase 0: backup

```bash
# Copy your source library to an independent backup
robocopy \\NAS\share\my-books E:\backup\my-books-2026-05-25 /MIR /Z
```

## Verify prerequisites

```bash
cd /path/to/ebook-library-organizer/scripts
python check_prerequisites.py
# fix any "MISSING" reports before continuing
```

## Phase 1: triage

```bash
# Dry run
python phase1_triage.py \
  --source "//NAS/share/my-books" \
  --plan-csv ~/ebook-cleanup/plan/phase1_moves.csv \
  --review-csv ~/ebook-cleanup/plan/phase1_needs_id.csv

# Open the CSV in Excel, look for anything unexpected:
#  - books mis-classified as non-books?
#  - folders that should be moved together but got split?
# If so: add --whole-folder-move arguments and re-run.

# Apply
python phase1_triage.py \
  --source "//NAS/share/my-books" \
  --plan-csv ~/ebook-cleanup/plan/phase1_moves.csv \
  --apply --log-csv ~/ebook-cleanup/logs/phase1_executed.csv
```

Typical output: hundreds to thousands of non-book files quarantined.

## Phase 2: deduplication

```bash
# Dry run + summary (one row per duplicate group)
python phase2_dedup.py \
  --source "//NAS/share/my-books" \
  --plan-csv ~/ebook-cleanup/plan/phase2_moves.csv \
  --summary-csv ~/ebook-cleanup/plan/phase2_summary.csv

# Open phase2_summary.csv, sort by size_mb desc.
# Verify the script picks the best copy for each group.
# If you disagree with any winner, edit the plan CSV manually (delete the row)
# or change `winner_kept` and corresponding `current_relpath`.

# Apply
python phase2_dedup.py \
  --source "//NAS/share/my-books" \
  --plan-csv ~/ebook-cleanup/plan/phase2_moves.csv \
  --apply --log-csv ~/ebook-cleanup/logs/phase2_executed.csv
```

## Phase 3: merge handbook chapter fragments

Only if you have multi-PDF handbooks (e.g., engineering reference books split into chapter PDFs). Skip if not.

```bash
python phase3_merge_handbooks.py \
  --source "//NAS/share/my-books" \
  --handbook-base "//NAS/share/my-books/Engineering/Handbooks" \
  --apply --log-csv ~/ebook-cleanup/logs/phase3_executed.csv
```

## Phase 4: OCR

```bash
# Step 1: scan for needs-OCR candidates (reads first 5 pages of each PDF)
python phase4_ocr_scan.py \
  --source "//NAS/share/my-books" \
  --output ~/ebook-cleanup/plan/phase4_needs_ocr.csv

# Step 2: optionally filter out books you don't want OCR'd
python phase4_filter_queue.py \
  --input ~/ebook-cleanup/plan/phase4_needs_ocr.csv \
  --output-queue ~/ebook-cleanup/plan/phase4_ocr_queue.csv \
  --output-skipped ~/ebook-cleanup/plan/phase4_ocr_skipped.csv

# Step 3: actually run OCR (this is the slow phase — hours)
mkdir -p /tmp/ocr_scratch
python phase4_ocr.py \
  --queue ~/ebook-cleanup/plan/phase4_ocr_queue.csv \
  --source "//NAS/share/my-books" \
  --local-tmp /tmp/ocr_scratch \
  --workers 4 --jobs-per-book 4 \
  --log-csv ~/ebook-cleanup/logs/phase4_executed.csv \
  --fail-csv ~/ebook-cleanup/logs/phase4_failed.csv
```

The script is resumable — Ctrl+C is safe, re-run to continue.

## Phase 4.5: OCR quality audit + re-OCR

```bash
# Score every OCR'd book
python phase4_5_quality.py \
  --executed-csv ~/ebook-cleanup/logs/phase4_executed.csv \
  --source "//NAS/share/my-books" \
  --output ~/ebook-cleanup/plan/phase4_quality_report.csv

# Open the CSV. Books are sorted worst-first.
# Anything below overall_score 0.35 OR with empty_page_ratio > 0.5 is a candidate.

# Re-OCR with aggressive flags
python phase4_5_reocr.py \
  --quality-report ~/ebook-cleanup/plan/phase4_quality_report.csv \
  --source "//NAS/share/my-books" \
  --local-tmp /tmp/ocr_scratch \
  --workers 4 \
  --log-csv ~/ebook-cleanup/logs/phase4_5_executed.csv \
  --fail-csv ~/ebook-cleanup/logs/phase4_5_failed.csv
```

## Phase 5: Calibre import

```bash
# Generate the import plan
python phase5_plan.py \
  --source "//NAS/share/my-books" \
  --output ~/ebook-cleanup/plan/phase5_import_plan.csv

# Bulk import to a NEW Calibre library on local SSD
python phase5_apply.py \
  --plan ~/ebook-cleanup/plan/phase5_import_plan.csv \
  --source "//NAS/share/my-books" \
  --calibre-library "D:/Calibre Library" \
  --apply --log-csv ~/ebook-cleanup/logs/phase5_executed.csv
```

Then **open Calibre.exe, point at `D:/Calibre Library`, select all, run Edit metadata → Download metadata and covers**. Wait 20–40 min. Accept the matches.

## Phase 5b: ISBN-based fetch for the leftovers

```bash
python phase5b_isbn_fetch.py \
  --calibre-library "D:/Calibre Library" \
  --workers 4 \
  --log-csv ~/ebook-cleanup/logs/phase5b_executed.csv \
  --fail-csv ~/ebook-cleanup/logs/phase5b_failed.csv
```

## Phase 8: hierarchical category tags

```bash
# Dry run — review the proposal CSV
python phase8_categorize.py \
  --calibre-library "D:/Calibre Library" \
  --output ~/ebook-cleanup/plan/phase8_proposed.csv

# If you don't like the rules, edit scripts/category_rules.py and re-run

# Apply
python phase8_categorize.py \
  --calibre-library "D:/Calibre Library" \
  --apply --log-csv ~/ebook-cleanup/logs/phase8_executed.csv
```

## Phase 9: category-folder export

```bash
python phase9_export_categories.py \
  --calibre-library "D:/Calibre Library" \
  --output-root "//NAS/share/my-clean-library"
```

Result: `//NAS/share/my-clean-library/` is a folder you can browse with any file manager, organised by category, one book per file.

## Final state on NAS

```
\\NAS\share\
├── my-clean-library/        ← USE THIS. Category-organised, browse with Explorer.
├── my-books/                ← Original (now with _recycle/, _non_books/ inside). Delete after verifying.
└── backup\my-books-2026-05-25/  ← Your Phase 0 backup. Keep for a few weeks.
```

And locally on your SSD:
```
D:\
└── Calibre Library\         ← Working Calibre library. Open Calibre.exe to use.
```
