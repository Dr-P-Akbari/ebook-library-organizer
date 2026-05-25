# Troubleshooting

Common errors and fixes, in roughly the order you'll hit them.

## Phase 1: `[WinError 5] Access is denied` when moving

The source share is read-only or your user doesn't have write permissions on the NAS. Mount as a user with write access, or run the script as that user.

## Phase 2: Hashing is very slow

Hashing 30 GB over SMB takes 20–40 minutes. Per-file SHA-1 reads every byte. This is unavoidable for content-hash dedup — but if you have a local backup, run Phase 2 against the backup instead, then sync the resulting moves to the NAS.

## Phase 3: `qpdf returned exit code 3` but the file still exists

Exit code 3 means "warnings only" in qpdf-speak. The script checks for this and accepts the output if the file is valid. If you see `qpdf_err_rc=3` in the log AND the output PDF is missing, the file genuinely failed — usually due to a broken stream in one of the chapter PDFs. Fix: open the broken chapter in Acrobat and re-save, then re-run Phase 3 for that handbook.

## Phase 4: OCR hangs on one book

One book occasionally hits a `subprocess.TimeoutExpired` after 1 hour. Almost always a corrupt PDF page stream. The script logs it to `phase4_failed.csv` and moves on. Manually skip that book or pre-process it with `qpdf --linearize broken.pdf cleaned.pdf` and try again.

## Phase 4: `OCR engine does not have language data for the following requested languages`

You passed `--language deu+fra` but Tesseract only has English installed. Either:
- Install the language pack (see `prerequisites.md`)
- Drop the language flag and use English-only

## Phase 4: `The program 'unpaper' could not be executed`

You're on Windows and used `--extra-arg "--clean"`. `unpaper` isn't on Windows by default. Drop `--clean`. The OCR quality difference without `--clean` is usually small.

## Phase 4 / 4.5: All books fail instantly (< 1s each)

The flags you passed aren't compatible with your `ocrmypdf` version. Common causes:
- Missing language pack → see above
- Missing `unpaper` → see above
- `--clean-final` was deprecated in newer versions

Run `ocrmypdf --version` and `ocrmypdf --help | head -50` to see which flags are accepted.

## Phase 5: `Another calibre program is running`

Calibre's database is locked because you have the GUI open. Close Calibre completely (including the system tray icon). Re-run.

## Phase 5: Books are imported but have garbage titles like `(Malestrom)` as author

This is expected. Calibre's import auto-extracts title/author from the filename, which for messy libraries gives garbage. The fix is the next step: **in the Calibre GUI**, select all books → right-click → Edit metadata → Download metadata and covers. This is the most effective way to fix metadata in bulk; the CLI ISBN fetch in Phase 5b is a follow-up for the leftovers.

## Phase 5b: Most fetches time out

The metadata sources (Google Books, Open Library, Amazon via DuckDuckGo) rate-limit aggressive scripts. Three options:
1. Reduce parallelism: `--workers 2` instead of 4
2. Just accept the failures — they're books with un-extractable ISBNs, the user can edit them later in Calibre
3. Use the Calibre GUI instead — it handles rate limits better

## Phase 8: All Žižek books got tagged `architecture.construction.materials`

A title or author word matched a regex too broadly. Edit `category_rules.py` — most likely the `Wood` or `Glass` or `Materials` pattern is matching something inside a title like "Hollywood" or "Glassman". Add word boundaries (`\b...\b`) or restrict to specific contexts.

## Phase 8: `set_metadata` set tags to `+_needs-review` literally

Calibre's CLI `--field tags:+foo` doesn't append — it replaces. The `+` becomes part of the tag literally. To preserve existing tags, fetch current tags first (via `calibredb list`), then set the union. The `phase8_categorize.py` script handles this correctly; if you're invoking `calibredb` manually, mind this gotcha.

## Phase 9: Copy fails halfway through

Network drop. Re-run — the script checks `if dst.exists()` before each copy so it'll resume.

## OCR'd text has lots of garbled characters

This is OCR limitation, not a bug. For a noisy scan, ~95% character accuracy gives ~50% word accuracy after error compounding. Improve by:
- Re-OCR with `--image-dpi 600` (5× slower but more accurate)
- Use `--deskew --rotate-pages` (in Phase 4.5 by default)
- For non-English content, install the right language pack
- For unusual scripts (Persian, Arabic, Chinese), Tesseract is mediocre — switch to PaddleOCR for those specific books

## All my hierarchical tags show up flat in the Calibre GUI

In Calibre Preferences → Look & feel → Tag browser, ensure "Group tags into sub-categories using" is set to `.` (period). That's the default but worth checking.

## After Phase 9 my NAS folder has duplicate filenames

Two different Calibre book IDs ended up with the same `<Author> - <Title>.pdf` filename in the same category folder. The second copy is silently skipped. To merge those duplicate IDs in Calibre: select the two book entries, right-click → Merge book records.
