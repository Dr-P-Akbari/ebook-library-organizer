# Safety

Every modification this pipeline makes is recoverable. This document explains how.

## Before you start: BACK UP

This pipeline moves and renames a lot of files. Before running any phase, copy your source library to a separate drive or NAS share. Not the same NAS share — a different one, or an external USB drive. If something goes wrong, you'll want a completely independent copy.

Rule of thumb: if losing your library would ruin your week, back it up first.

## The quarantine model

Nothing is deleted. Anything the pipeline moves out of "the library" ends up in one of these subfolders inside the source path:

| Folder | What it contains | Created by |
|---|---|---|
| `_recycle/` | Broken Calibre artefacts, OS junk files | Phase 1 |
| `_recycle/duplicates/` | Loser copies from content-hash dedup | Phase 2 |
| `_recycle/handbook_fragments/<name>/` | Chapter PDFs after Phase 3 merge | Phase 3 |
| `_recycle/pre-ocr/` | Original PDFs before OCR overwrote them | Phase 4 |
| `_recycle/pre-ocr-v2/` | Phase-4-OCR'd PDFs before Phase 4.5 re-OCR | Phase 4.5 |
| `_non_books/cad/` | DWG, EPS, DWF files | Phase 1 |
| `_non_books/audio/` | MP3, WAV | Phase 1 |
| `_non_books/coursework/` | PowerPoints, Word docs | Phase 1 |
| `_non_books/images/` | Loose JPGs that aren't book scans or covers | Phase 1 |
| `_non_books/misc/` | NFO, XPS, HTM, BAK | Phase 1 |
| `_non_books/projects/<name>/` | Coherent project archives (CAD+PDFs+specs) | Phase 1 (manual `--whole-folder-move` config) |

After a few weeks of using your new library, when you're confident nothing important was wrongly quarantined, you can delete these folders to reclaim disk space.

## Operation logs (rollback)

Every `--apply` invocation writes to a CSV log. Each row records one operation:

- `phase1_executed.csv`: `src_relpath, dst_relpath, reason, ts` per move
- `phase2_executed.csv`: `src_relpath, dst_relpath, sha1, ts` per dedup move
- `phase3_executed.csv`: `handbook, chapters, output_pdf, recycled_folder, ts`
- `phase4_executed.csv`: `relpath, size_mb, pages, elapsed_s, ts` per OCR
- `phase4_5_executed.csv`: `relpath, size_mb, tier, source, elapsed_s, ts` per re-OCR
- `phase5_executed.csv`: `tags, n, elapsed_s, rc, ts` per Calibre import batch
- `phase5b_executed.csv`: `id, pdf, isbn, ts` per successful ISBN fetch
- `phase8_executed.csv`: `id, tags, ok, ts` per category-tag application

The CSVs are sufficient to:
- Verify what changed (Excel/Numbers/grep on the CSV)
- Reverse changes by reading the log and inverting each operation (write your own rollback script — none ships in this repo, since we've never needed one in production)
- Audit later ("when did I OCR this book?")

## Resumability

If a long-running phase (Phase 4 OCR especially) crashes or you Ctrl+C it:

1. Don't worry. The log has all the books processed so far.
2. Re-run the same command. It will read the log, skip already-done items, and continue.

This works because every script loads the executed-log into a "done" set at startup and filters the queue against it.

## Calibre's own safety net

Inside Calibre, every metadata edit is undoable (`Ctrl+Z`). If Phase 5b's ISBN fetch wrongly tagged a book with a different edition's metadata, just open the book in Calibre's edit-metadata dialog and revert. Phase 5b's log lets you find which books got auto-fetched.

## What this pipeline will NEVER do

- Delete files permanently (always quarantine)
- Modify a file's contents in place without keeping the original (OCR moves the pre-OCR version to `_recycle/pre-ocr/` first)
- Run without an explicit `--apply` flag when you're in dry-run mode
- Touch your `~/Documents` or other system folders — it only operates inside `--source`, `--calibre-library`, and `--output-root` paths you explicitly pass

## If something goes wrong

1. Stop. Don't re-run anything.
2. Look at the most recent log CSV. The last row tells you the most recent successful operation.
3. Compare the source tree to your backup (Phase 0).
4. If a script malfunctioned, file an issue with the log CSV attached.
