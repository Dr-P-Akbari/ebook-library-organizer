# ebook-library-organizer

[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org)
[![Claude Code skill](https://img.shields.io/badge/Claude_Code-skill-orange.svg)](https://docs.claude.com/en/docs/claude-code/skills)
[![Status: works on my 30 GB library](https://img.shields.io/badge/status-shipped-brightgreen.svg)](#)

An **ebook library organizer** / **library cleanup pipeline** — a multi-phase, safe, resumable workflow for cleaning up large messy ebook collections. The kind that accumulates over years on a NAS share: thousands of PDFs and EPUBs with no metadata, scanned books that aren't searchable, duplicates across folders, fragmented handbook chapter PDFs, garbage filenames like `(Malestrom)` and `1156_alt.pdf`.

**Works for any domain** — fiction, science, law, medicine, history, business, cookbooks. The pipeline itself (dedup, OCR, Calibre import, hierarchical tagging) is domain-agnostic. The categorisation rules are pluggable presets — the repo ships with an architecture preset (the example it was built with) and a fiction preset, and you can write your own in 50 lines of Python.

Also known as: ebook organizer · library organizer · ebook cleanup tool · Calibre library deduplicator · PDF library OCR pipeline · ebook metadata cleanup. Originally built to rescue a real 30 GB / 4,657-file ebook library in a single working session, then generalised as a Claude Code skill.

## What it does

A nine-phase safe pipeline. Every phase is **dry-run first**, every operation is **logged** for rollback, and nothing is permanently deleted — only moved to a `_recycle/` quarantine subtree.

| Phase | What it does |
|---:|---|
| 1 | **Triage**: separate non-books (CAD, audio, course slides) from real books |
| 2 | **Dedup**: SHA-1 content-hash to find true duplicates across folders |
| 3 | **Merge handbooks**: combine chapter-PDF folders into single PDFs via `qpdf` |
| 4 | **OCR**: parallel `ocrmypdf` on scanned PDFs, local-SSD pattern for speed |
| 4.5 | **OCR quality audit**: score each result, re-OCR bad ones with aggressive flags |
| 5 | **Calibre import**: bulk-import to a fresh Calibre library with initial tags |
| 5b | **ISBN-based metadata**: extract ISBNs from OCR'd text, fetch titles/authors/covers |
| 8 | **Hierarchical tags**: apply category tree (`architecture.history.modern` etc.) |
| 9 | **Category-folder export**: copy each book ONCE into its primary category folder for filesystem browsing |

> Phases 6 and 7 of the original session were merged into 5 and 9; numbering is preserved for continuity.

## Result on the reference library

| | Before | After |
|---:|---:|---:|
| Files | 4,657 | 857 books |
| Size | 29.17 GB | 22 GB |
| Folders | 35 messy, overlapping | hierarchical category tree |
| Duplicates | 173 (4.7 GB wasted) | 0 |
| Handbook fragments | 2,300 chapter PDFs | 70 merged handbooks |
| Searchable | filenames only | **full-text** (246 OCR'd) |
| Catalogued | none | 857 with hierarchical tags, ~600 with rich metadata |

## Quick start

### 1. Install prerequisites

See [`references/prerequisites.md`](references/prerequisites.md). TL;DR for Windows:

```powershell
winget install calibre.calibre
winget install UB-Mannheim.TesseractOCR
winget install QPDF.QPDF
# Ghostscript: install manually from https://www.ghostscript.com/releases/
pip install ocrmypdf pypdf
```

For macOS:
```bash
brew install calibre tesseract qpdf ghostscript
pip install ocrmypdf pypdf
```

### 2. Verify

```bash
cd scripts
python check_prerequisites.py
```

### 3. Use the skill in Claude Code

Drop this folder into your skills directory:
```
~/.claude/skills/ebook-library-organizer/
```

Then in Claude Code:
> "Please help me organize my messy ebook library at //NAS/share/books"

Claude will read `SKILL.md` and walk you through the phases.

### 4. Or run scripts directly

Every script accepts `--help` and has explicit `--apply` flags for safety. Example:

```bash
# Phase 1: dry run
python scripts/phase1_triage.py --source "//NAS/share/books" --plan-csv plan.csv

# Review plan.csv in Excel, then apply
python scripts/phase1_triage.py --source "//NAS/share/books" --plan-csv plan.csv \
                                --apply --log-csv executed.csv
```

## Safety guarantees

1. **Dry-run first.** No script that modifies anything runs without explicit `--apply`.
2. **Logs everywhere.** Every move, every Calibre edit, every OCR pass is recorded.
3. **Quarantine, not delete.** Files go to `_recycle/` or `_non_books/` — you decide when to delete.
4. **Resumable.** Long phases can be Ctrl+C'd and resumed; already-done items are skipped.
5. **Idempotent.** Re-running a phase against already-processed data is a no-op.

## Customisation

The pipeline ships with rules tuned for **architecture / urban-design / philosophy / engineering** libraries. Adapt by editing:

- `scripts/category_rules.py` — hierarchical tag rules. Add patterns for your domain (fiction, law, medicine, etc.) by extending the `TITLE_RULES` list.
- `scripts/phase5_plan.py` — folder→tag mapping at import time. Edit the `DEFAULT_FOLDER_TAGS` dict or pass `--tag-map mapping.json`.
- `scripts/phase4_filter_queue.py` — what to skip from OCR. Defaults skip image-heavy magazines.

See [`references/customization.md`](references/customization.md) for examples.

## Repository layout

```
ebook-library-organizer/
├── SKILL.md                    ← the Claude Code skill instructions
├── README.md                   ← this file
├── LICENSE                     ← MIT
├── scripts/
│   ├── check_prerequisites.py
│   ├── common.py               ← shared helpers (path sanitisation, calibredb interop)
│   ├── phase1_triage.py
│   ├── phase2_dedup.py
│   ├── phase3_merge_handbooks.py
│   ├── phase4_ocr_scan.py
│   ├── phase4_filter_queue.py
│   ├── phase4_ocr.py
│   ├── phase4_5_quality.py
│   ├── phase4_5_reocr.py
│   ├── phase5_plan.py
│   ├── phase5_apply.py
│   ├── phase5b_isbn_fetch.py
│   ├── phase8_categorize.py
│   ├── phase9_export_categories.py
│   └── category_rules.py       ← edit this for your domain
├── references/
│   ├── prerequisites.md
│   ├── safety.md
│   ├── troubleshooting.md
│   └── customization.md
└── examples/
    ├── example_run.md          ← walkthrough of a real run
    └── example_tag_map.json    ← sample folder→tag override
```

## Related projects (honest comparison)

There are existing tools in this space — most are older, more narrowly scoped, and not Claude Code skills.

| | This project | [na--/ebook-tools](https://github.com/na--/ebook-tools) | [raul23/organize-ebooks](https://github.com/raul23/organize-ebooks) | [phiroict/calibre-ebook-cleaner](https://github.com/phiroict/calibre-ebook-cleaner) |
|---|:-:|:-:|:-:|:-:|
| Maintained | new (2026) | ⚠ stale since 2017 | active (Python port of #2) | minimal |
| Language | Python | Bash | Python | Python |
| Cross-platform | Win/Mac/Linux | Linux-best | All | All |
| Content-hash deduplication | ✅ | ❌ | ❌ | ❌ |
| OCR for full-text search | ✅ + quality audit + re-OCR | OCR only for ISBN extraction | OCR only for ISBN | ❌ |
| Handbook chapter merging (qpdf) | ✅ | ❌ | ❌ | ❌ |
| Calibre bulk import | ✅ with tags | ✅ single-book rename | ✅ | ❌ |
| ISBN extraction sophistication | basic regex+checksum | **gold standard** (multi-source, archive-aware) | inherits #2's strategy | ❌ |
| Hierarchical category tags | ✅ pluggable presets | ❌ | ❌ | ❌ |
| Category-folder export for browsing | ✅ | ❌ | ❌ | ❌ |
| Claude Code skill | ✅ | ❌ | ❌ | ❌ |
| Battle-tested users | 1 (the author) | thousands since 2017 | smaller user base | small |

### When to use what

- **Use [ebook-tools](https://github.com/na--/ebook-tools)** if you just want filename normalisation via ISBN lookup. It's the battle-tested option, even if stale.
- **Use this project** if you have the full mess: thousands of files, duplicates everywhere, scans needing OCR, fragmented multi-PDF handbooks, no metadata, want hierarchical categories AND a browseable folder tree on a NAS.
- **Use [Calibre-Web-Automated](https://github.com/crocodilestick/Calibre-Web-Automated)** if you want a server / web UI instead of a one-shot cleanup pipeline. Different category entirely.

## Caveats and known limitations

- **OCR accuracy is not perfect.** Tesseract typically scores 95–99% on clean English text, 85–95% on architecture/photo books with stylised fonts. Foreign-language books need the relevant Tesseract language pack.
- **Calibre over SMB doesn't work.** Build the Calibre library on a local SSD, sync the curated result to NAS via Phase 9.
- **Metadata fetching is rate-limited.** The recommended path is to bulk-fetch via Calibre's GUI ("Download metadata") which handles throttling automatically. The CLI ISBN fetch in Phase 5b is a fallback for what the GUI couldn't match.
- **Hardlinks don't cross volumes.** Phase 9 makes file copies, not links. Disk usage doubles temporarily.

## License

MIT. See [`LICENSE`](LICENSE).

## Contributing

Pull requests welcome, especially:
- Domain-specific category rule packs (fiction, law, medicine, sciences)
- macOS / Linux compatibility fixes
- Better OCR engines (PaddleOCR, Surya) as alternatives to Tesseract
- Plugin packaging (`plugin.json` + claude-code plugin install)

## Credit

Originally built by **Dr. P. Akbari** in collaboration with **Claude** (Anthropic's Claude Code agent) over a single multi-hour session, rescuing a real 30 GB ebook library. The pipeline was validated against that library before being generalised for public release. See [`AUTHORS.md`](AUTHORS.md) for the full attribution and dependency list.
