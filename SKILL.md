---
name: ebook-library-organizer
description: |
  Use this skill whenever the user wants to clean up, organize, deduplicate, OCR, or
  catalog a messy ebook library — especially when they describe a large pile of PDF /
  EPUB / DJVU files on a NAS share or external drive with poor metadata, scanned
  books that aren't searchable, duplicate copies in multiple folders, broken Calibre
  imports, fragmented chapter PDFs, or filename garbage like "(Malestrom)" tags
  and ISBNs-as-titles. Trigger on phrases like "organize my ebooks", "Calibre
  library is a mess", "audit this book collection", "ocr these scans", "deduplicate
  pdfs", "fix my Kindle library", "make my books searchable", "categorize my
  research papers", "I have thousands of pdfs and can't find anything". Also use
  proactively when a user shows or mentions a network share with thousands of
  unmatched book files. This skill drives a safe, dry-run-first, multi-phase
  pipeline: inventory → triage non-books → content-hash deduplication → handbook
  chapter merging → OCR with quality audit → Calibre import → ISBN-based metadata
  fetch → hierarchical category tags → category-folder export. Every phase is
  reversible via per-operation logs.
---

# Ebook Library Organizer

## Why this skill exists

Most people with large ebook collections have the same problem: years of accumulated PDF/EPUB downloads from different sources, sitting in messy folders on a NAS, with no proper metadata, lots of duplicates, scanned books that aren't searchable, fragmented multi-PDF handbooks, and filenames that lie. They want to:

- Find a specific book in seconds
- Search **inside** their books (full-text)
- Browse by subject category, not by random folder
- Stop wasting disk space on duplicates
- Have a real catalog (titles, authors, covers) instead of garbled filenames

This skill provides the entire pipeline to fix all of that, safely. **The framework is domain-agnostic** — it works for fiction, science, law, medicine, business, cookbooks, anything. The default *categorisation rules* ship as an architecture/urban-design/philosophy/engineering preset (it's what the original author had) but **you should swap that preset for your domain** before running Phase 8. See `scripts/category_rules.py` and `examples/category_rules_fiction_preset.py`.

## When to use

Trigger this skill aggressively when the user describes:
- A "messy", "huge", "unorganized" ebook / PDF / book / Calibre library
- Books on a NAS, network share, or external drive that they can't find anything in
- Scans that aren't searchable
- Duplicates across folders
- Calibre that broke or never finished importing
- Wanting to "categorize", "tag", "audit", or "consolidate" research papers
- Hundreds-to-thousands of PDFs with no metadata

**Do NOT trigger** for: ebooks already neatly tagged in a working Calibre library, single-book operations, reading apps (Kindle/Kobo setup), or non-book PDF organisation (invoices, contracts, etc.).

## The pipeline at a high level

There are **9 phases**. Each is independently safe (dry-run first, log of every operation, restorable). Run them in order on first use. Resume mid-pipeline anytime by re-running a phase — every script is idempotent.

| Phase | What it does | Reversible via |
|---:|---|---|
| 0 | Backup. Manual, by the user. | n/a |
| 1 | **Triage**: move non-books (CAD, audio, images, junk) out of the library | `phase1_executed.csv` |
| 2 | **Dedup**: SHA-1 content hash, keep one of each, quarantine the rest | `phase2_executed.csv` |
| 3 | **Merge handbooks**: combine chapter-PDF folders into single PDFs via qpdf | `phase3_executed.csv` |
| 4 | **OCR**: parallel ocrmypdf on scanned PDFs, copying via local SSD for speed | originals backed up to `_recycle/pre-ocr/` |
| 4.5 | **OCR quality audit**: score each OCR'd book, re-OCR bad ones with aggressive flags | originals backed up to `_recycle/pre-ocr-v2/` |
| 5 | **Calibre import**: bulk-import to a fresh Calibre library with folder-derived tags | Calibre's own database |
| 5b | **Metadata fetch**: extract ISBNs from page text, look up titles/authors/covers | per-book log |
| 8 | **Hierarchical tags**: apply category tree (`architecture.history.modern` etc.) to all books | per-book log |
| 9 | **Category-folder export**: copy each book ONCE into its primary category folder for filesystem browsing | none — read-only export |

> Phase numbering is non-contiguous (4.5, no 6/7) because the original development session had a few branches we trimmed. Don't worry about it — follow the order in the table.

## Required tools

Before starting, the user needs these installed. The `references/prerequisites.md` file has full install instructions per OS.

| Tool | What we use it for | Free? |
|---|---|---|
| **Calibre** | catalog database, GUI, `calibredb` CLI | yes (GPL) |
| **Tesseract OCR** | OCR engine | yes (Apache) |
| **Ghostscript** | PDF rasterisation for OCR | yes (AGPL personal) |
| **qpdf** | merging chapter PDFs | yes (Apache) |
| **`ocrmypdf`** (Python) | wraps Tesseract + adds searchable text layer | yes (MPL) |
| **`pypdf`** (Python) | reading PDF metadata + pages | yes (MIT) |
| **`pdfplumber`** (Python) | optional, alternative reader | yes (MIT) |
| **`isbnlib`** (Python) | optional ISBN validation | yes (LGPL) |

## How to drive this skill

When you (Claude) help a user with this skill:

### 1. Capture intent and check prerequisites

Ask the user:
1. **Where is the messy library?** (path)
2. **Where should the clean Calibre library go?** (recommend local SSD, not NAS — Calibre over SMB has known case-sensitivity bugs)
3. **Where should the final category-folder export go?** (the user's "browseable" view, can be on NAS)
4. **Have they got a backup?** This is non-negotiable. If no backup, stop and help them make one before any phase runs.

Then run the prerequisites check:
```bash
python scripts/check_prerequisites.py
```
This reports which tools are missing and links to install commands.

### 2. Phase 0: backup

If the user has no backup, walk them through making one. Options:
- Copy the source folder to a separate drive
- Use Windows File History / Time Machine
- rsync to another NAS

**Don't proceed until backup is confirmed.**

### 3. Phase 1: triage (dry-run, review, apply)

```bash
# Dry run — writes a CSV of every proposed move, moves NOTHING
python scripts/phase1_triage.py \
  --source "<source library path>" \
  --plan-csv plan/phase1_moves.csv

# User reviews plan/phase1_moves.csv in Excel/text editor

# Apply once approved
python scripts/phase1_triage.py \
  --source "<source library path>" \
  --plan-csv plan/phase1_moves.csv \
  --apply \
  --log-csv logs/phase1_executed.csv
```

What it identifies:
- Non-book file types (CAD `.dwg/.eps`, audio `.mp3/.wav`, images `.jpg`, Office docs, etc.)
- Broken Calibre artefacts at the library root (corrupted `metadata.db`, `calibre_test_*.txt` files)
- Junk OS files (`.DS_Store`, `Thumbs.db`)
- "Page-scan books" — folders of sequentially-numbered JPGs that ARE the book (these are detected and left alone — moving the JPGs would destroy the book)
- "Coherent project archives" — folders mixing CAD + PDFs + Word docs that should travel together (don't split them)

Everything is **moved**, not deleted, into `<source>/_non_books/<category>/` or `<source>/_recycle/` for review. Nothing is destroyed.

### 4. Phase 2: dedup

```bash
python scripts/phase2_dedup.py \
  --source "<source library path>" \
  --plan-csv plan/phase2_moves.csv \
  --summary-csv plan/phase2_summary.csv

# Review plan/phase2_summary.csv — one row per duplicate group (sortable in Excel)

python scripts/phase2_dedup.py \
  --source "<source library path>" \
  --plan-csv plan/phase2_moves.csv \
  --apply --log-csv logs/phase2_executed.csv
```

Strategy: two-stage.
1. Group all books by **exact byte size** (cheap)
2. Within each size collision, SHA-1 hash the files
3. Among files with identical hash, pick a **winner** using a scoring function: prefer files NOT in junk folders (Reading now, NewNeedcategorize), prefer descriptive filenames over ones with rip-site tags (`nebks.com`, `bookfi`, `_alt`), prefer shorter folder depth.
4. Quarantine losers to `_recycle/duplicates/<original-path>/`

In our reference run this recovered **4.7 GB** of pure duplicates from a 29 GB library.

### 5. Phase 3: handbook merging

Many engineering handbooks (Mechanical Engineers', Perry's Chemical, Roark's Formulas, etc.) are distributed as one PDF per chapter — turning a single 1000-page book into 100 separate files. This phase detects those folders and uses `qpdf --empty --pages` to concatenate them into a single PDF.

```bash
python scripts/phase3_merge_handbooks.py \
  --source "<source library path>" \
  --handbook-base "<source>/Studies/All Handbooks/" \
  --apply --log-csv logs/phase3_executed.csv
```

Chapter ordering: front matter (`_fm`, `_pref`, `_toc`, `_how`) first, then numbered chapters, then index (`_ind*`, `_app*`). The original fragment folder gets moved to `_recycle/handbook_fragments/<HandbookName>/` after success.

### 6. Phase 4: OCR (the long step)

```bash
# Step 1: scan to find which PDFs need OCR
python scripts/phase4_ocr_scan.py \
  --source "<source library path>" \
  --output plan/phase4_needs_ocr.csv

# Step 2 (optional): filter out image-heavy magazines you don't want to OCR
python scripts/phase4_filter_queue.py \
  --input plan/phase4_needs_ocr.csv \
  --output-queue plan/phase4_ocr_queue.csv \
  --output-skipped plan/phase4_ocr_skipped.csv

# Step 3: run parallel OCR. SLOW. Hours for hundreds of books.
python scripts/phase4_ocr.py \
  --queue plan/phase4_ocr_queue.csv \
  --source "<source library path>" \
  --local-tmp "<local SSD path for fast working copy>" \
  --workers 4 --jobs-per-book 4 \
  --log-csv logs/phase4_executed.csv \
  --fail-csv logs/phase4_failed.csv
```

Why a local working dir: OCR reads/writes the whole PDF many times. Doing that over SMB is 5-10× slower than local. Pipeline: copy SMB→local, OCR locally, move SMB original to `_recycle/pre-ocr/`, copy OCR'd version back to SMB.

The script is **resumable**: re-run after a crash, it'll skip books already in the executed log.

### 7. Phase 4.5: OCR quality audit and targeted re-OCR

```bash
# Score each OCR'd book on dictionary hits, empty-page ratio, special-char noise
python scripts/phase4_5_quality.py \
  --executed-csv logs/phase4_executed.csv \
  --source "<source library path>" \
  --output plan/phase4_quality_report.csv

# Review plan/phase4_quality_report.csv (sorted worst first)

# Re-OCR bad books with aggressive flags (--force-ocr --deskew --rotate-pages --image-dpi 400)
python scripts/phase4_5_reocr.py \
  --quality-report plan/phase4_quality_report.csv \
  --source "<source library path>" \
  --local-tmp "<local tmp path>" \
  --log-csv logs/phase4_5_executed.csv
```

Why re-OCR exists: the default `--skip-text` ocrmypdf flag preserves any existing text layer. Many PDFs have *stub* text layers (a hidden character per page from some earlier tool) that fool `--skip-text` into doing nothing. Re-OCR with `--force-ocr` overrides this and gets real text.

The OCR text quality scoring uses: dictionary-hit ratio, average word length, special-character density, empty-page ratio. A real book on first OCR pass scores 0.5-0.7. Genuinely failed OCR scores below 0.3.

### 8. Phase 5: Calibre import

```bash
# Generate the import plan (which folder → which tag)
python scripts/phase5_plan.py \
  --source "<source library path>" \
  --output plan/phase5_import_plan.csv

# Apply: creates Calibre library on local SSD, bulk-imports with --tags
python scripts/phase5_apply.py \
  --plan plan/phase5_import_plan.csv \
  --source "<source library path>" \
  --calibre-library "<local Calibre library path>" \
  --calibre-install "C:\Program Files\Calibre2" \
  --apply --log-csv logs/phase5_executed.csv
```

Why local SSD: Calibre over SMB hits case-sensitivity bugs that corrupt the database. Build locally, sync the result to NAS later.

After this phase, **tell the user to open Calibre, select all, and run Edit metadata → Download metadata and covers** in the GUI. The GUI's batch metadata fetcher is much more robust than CLI lookups (handles rate-limiting properly, shows ambiguous matches, lets the user pick). Expect ~30-50% of books to get rich metadata this way.

### 9. Phase 5b: ISBN-based metadata fetch

For the books that Calibre's GUI couldn't match (they have garbage filenames and no embedded title), extract ISBNs from the OCR'd page text and look them up.

```bash
python scripts/phase5b_isbn_fetch.py \
  --calibre-library "<local Calibre library path>" \
  --calibre-install "C:\Program Files\Calibre2" \
  --workers 4 \
  --log-csv logs/phase5b_executed.csv \
  --fail-csv logs/phase5b_failed.csv
```

How it's robust against OCR noise:
1. Regex requires digits-only ISBNs (OCR mis-reads with letters won't match)
2. ISBN-13 must start with `978` or `979`
3. Mathematical checksum validation (false-positive rate < 1%)
4. Keyword-anchored search ("ISBN ...") preferred over loose number matches

False negatives (missed ISBNs) are common — OCR damage prevents extraction in ~20-30% of cases. False positives (wrong ISBN matched to a real book) are very rare.

### 10. Phase 8: hierarchical category tags

```bash
# Dry run — proposes tags for every book, writes CSV
python scripts/phase8_categorize.py \
  --calibre-library "<local Calibre library path>" \
  --calibre-install "C:\Program Files\Calibre2" \
  --output plan/phase8_proposed.csv

# User reviews; can edit the CSV or the rules in phase8_categorize.py

# Apply
python scripts/phase8_categorize.py \
  --calibre-library "<local Calibre library path>" \
  --calibre-install "C:\Program Files\Calibre2" \
  --apply --log-csv logs/phase8_executed.csv
```

The rules file (`scripts/category_rules.py`) maps title/author patterns to hierarchical tags like:
- `architecture.architects.zaha-hadid`
- `philosophy.continental.zizek`
- `engineering.civil-structural`

Calibre's tag browser renders these as a tree when the `.` separator is used. A book can have multiple hierarchical tags (architecture book about Japan gets BOTH `architecture.regional.japan` AND `architecture.history.contemporary`).

**Edit `category_rules.py`** for your domain. The default rules are an EXAMPLE preset (architecture / urban-design / philosophy / engineering). For a fiction library, copy `examples/category_rules_fiction_preset.py` over `scripts/category_rules.py`. For other domains (medicine, law, sciences, history, cookbooks…), write your own rules following the same format — the file has a clear schema.

### 11. Phase 9: category-folder export

This is the most common "I just want to browse my books" request. It produces a parallel folder tree on the NAS where each book is filed under its primary category — actual file copies, not symlinks, one file per category, no duplicates across categories.

```bash
python scripts/phase9_export_categories.py \
  --calibre-library "<local Calibre library path>" \
  --calibre-install "C:\Program Files\Calibre2" \
  --output-root "<NAS path for the browseable library>"
```

Result:
```
<output-root>/
├── architecture/
│   ├── architects/
│   │   ├── zaha-hadid/
│   │   │   └── El Croquis - Zaha Hadid 1996-2001.pdf
│   │   ├── mies/
│   │   └── ...
│   ├── history/
│   ├── typology/
│   └── regional/
├── philosophy/
│   ├── continental/
│   │   ├── zizek/
│   │   ├── foucault/
│   │   └── ...
│   └── feminism/
├── engineering/
└── ...
```

Primary-tag selection: most specific (longest) hierarchical tag wins; ties broken alphabetically. Filenames are sanitized `<Author> - <Title>.<ext>` for sort-by-author within category.

## Safety guarantees

Every script in this skill follows these invariants:

1. **Dry-run first.** No script that modifies anything will run without an explicit `--apply` flag.
2. **Per-operation logs.** Every move, every Calibre metadata edit, every OCR pass is appended to a CSV log so it can be rolled back or audited.
3. **Quarantine, not delete.** Files are moved into `_recycle/` or `_non_books/` subtrees. The user decides when to permanently delete.
4. **Resumable.** If a long-running phase crashes mid-way, re-running it skips already-done items.
5. **Idempotent.** Re-running a phase against already-processed data is a no-op.

When helping a user run this skill, **always show them the dry-run output and confirm before they pass `--apply`.**

## Common gotchas (you'll hit these)

- **Calibre on SMB.** Don't put the Calibre library on a network share. Case-sensitivity differences between Windows and the SMB server corrupt Calibre's metadata.db. Build locally on SSD, sync to NAS only after Phase 9.
- **Hardlinks across volumes.** Phase 9 uses file copies, not symlinks. Symlinks across NAS shares are unreliable on Windows; hardlinks don't cross volumes. Just copy.
- **OCR temp space.** Plan for 2-5 GB free on the local SSD during Phase 4 — each book is copied locally for OCR, then back. Set `--local-tmp` to a fast SSD with room.
- **`unpaper` and `--clean`.** `ocrmypdf --clean` needs the `unpaper` binary, which isn't on Windows by default. Phase 4.5 deliberately omits `--clean` for this reason. Add it back if your platform has unpaper.
- **Calibre running.** `calibredb` won't write to a library if the Calibre GUI is open with that library loaded. Close Calibre before running Phases 5/5b/8.
- **`set_metadata --field tags:` REPLACES tags.** Calibre's CLI has no append-tag mode. To preserve existing tags while adding one, fetch current tags first, then set the union.

## What this skill does NOT do

- Audiobooks (use AudioBookShelf or Plex)
- Comics (separate Calibre library or Komga/Kavita)
- Removing DRM (separate tool: DeDRM plugin for Calibre)
- Format conversion (Calibre's own conversion does this fine)
- Watching a directory for new files (one-shot pipeline, not a daemon)

## References

- `references/prerequisites.md` — full install instructions per OS
- `references/safety.md` — rollback procedures, backup strategy
- `references/troubleshooting.md` — common error messages and fixes
- `references/customization.md` — how to adapt the category rules to your domain
- `examples/example_config.toml` — sample paths config
- `examples/example_run.md` — walkthrough of a real run

## Scripts (in `scripts/`)

| Script | Purpose |
|---|---|
| `check_prerequisites.py` | Verify all required tools are installed |
| `phase1_triage.py` | Phase 1: triage & quarantine non-books |
| `phase2_dedup.py` | Phase 2: content-hash dedup |
| `phase3_merge_handbooks.py` | Phase 3: merge chapter PDFs into single handbooks |
| `phase4_ocr_scan.py` | Phase 4: identify PDFs that need OCR |
| `phase4_filter_queue.py` | Phase 4: filter OCR candidates |
| `phase4_ocr.py` | Phase 4: parallel OCR with local-tmp pattern |
| `phase4_5_quality.py` | Phase 4.5: score OCR quality |
| `phase4_5_reocr.py` | Phase 4.5: re-OCR low-quality books with aggressive flags |
| `phase5_plan.py` | Phase 5: generate Calibre import plan |
| `phase5_apply.py` | Phase 5: bulk-import to Calibre with tags |
| `phase5b_isbn_fetch.py` | Phase 5b: extract ISBNs + fetch metadata |
| `phase8_categorize.py` | Phase 8: apply hierarchical category tags |
| `phase9_export_categories.py` | Phase 9: copy books into category-folder tree |
| `category_rules.py` | Editable rule table for Phase 8 |
| `common.py` | Shared helpers (path sanitisation, Calibre interop) |
