# Customisation

The framework is domain-agnostic — only the rule files need adaptation per library.

## The fast path: swap in a different preset

The repo ships with two example category presets:
- `scripts/category_rules.py` — architecture / urban-design / philosophy / engineering (default)
- `examples/category_rules_fiction_preset.py` — fiction (sci-fi / fantasy / mystery / literary / classics)

To switch domains:
```bash
cp examples/category_rules_fiction_preset.py scripts/category_rules.py
```

Then re-run Phase 8 against your Calibre library. Done.

For other domains (medicine, law, sciences, history, cookbooks, music…) the
fastest start is to copy the fiction preset and rewrite the `TITLE_RULES`
list with patterns for your authors / series / topics.

## The deeper customisations (when you need to go further)

## 1. Folder → tag mapping (Phase 5 import)

Edit `scripts/phase5_plan.py`, specifically the `DEFAULT_FOLDER_TAGS` dict at the top, OR pass `--tag-map mapping.json` with overrides:

```json
{
  "fiction": ["fiction"],
  "nonfiction/science": ["science"],
  "nonfiction/history": ["history"],
  "ttrpg/dnd": ["fiction.ttrpg.dnd"],
  "manuals": ["reference.manuals"]
}
```

Folder names should be lowercase. The first folder component of each book's relative path is matched against this map.

## 2. Hierarchical tag rules (Phase 8 categorisation)

Edit `scripts/category_rules.py`. The format:

```python
TITLE_RULES = [
    # (regex_pattern, [tags_to_add], reason_string),
    (r"Asimov|Foundation Series", ["fiction.sci-fi.asimov"], "Asimov"),
    (r"Cyberpunk", ["fiction.sci-fi.cyberpunk"], "Cyberpunk"),
    (r"\bcookbook\b|recipe", ["food.cookbook"], "cookbook"),
    ...
]
```

Regexes are matched case-insensitively against `"<title> | <authors>"`. A book accumulates ALL matching tags (so a "Foundation Series" Asimov book might end up with both `fiction.sci-fi.asimov` and `fiction.sci-fi.classic-era`).

### Anti-patterns to avoid

- Overly generic words (`Book`, `Volume`, `Edition`) will match almost everything. Use word boundaries: `\bvolume\b`.
- Substring matches across word boundaries cause false positives. `Wood` matches "Hollywood". Use `\bWood\b`.
- Long alternation chains like `(a|b|c|d|...|z)` get slow. Split into multiple smaller rules.

### Testing your rules

After editing, re-run Phase 8 in dry-run mode:

```bash
python scripts/phase8_categorize.py --calibre-library D:/Calibre --output proposed.csv
```

Then inspect `proposed.csv`. Look for:
- Books that got 0 hierarchical tags (only the `uncategorized` fallback) — your rules need to cover them
- Books with surprising tags — your rules have false positives
- The summary at the bottom showing top tags — does the distribution match what you expect?

Iterate. The rules in this repo went through 5–6 iterations.

## 3. OCR queue filter (Phase 4)

If your library has lots of magazines you don't want to OCR (typical: architecture/photography magazines where OCR adds little value), the default filter excludes common architecture magazine series. To add your own:

```bash
python scripts/phase4_filter_queue.py --input queue.csv --output-queue ocr.csv \
                                       --output-skipped skipped.csv \
                                       --skip-folder "Magazines/National Geographic" \
                                       --skip-folder "Magazines/Time" \
                                       --skip-name-pattern "^Time\b" \
                                       --skip-name-pattern "Vogue\s+\d"
```

For permanent additions, edit `DEFAULT_SKIP_FOLDERS` and `DEFAULT_SKIP_NAME_REGEXES` in `phase4_filter_queue.py`.

## 4. Penalty folders (Phase 2 dedup winner selection)

When the same content exists in multiple folders, the script picks one to keep. Penalty folders are paths that LOSE during this tie-break — typical: "Reading now", "Inbox", "To Categorize". Defaults are in `phase2_dedup.py`:

```python
DEFAULT_PENALTY_FOLDERS = {
    "reading now", "newneedcategorize", "convertedebook",
    "200 architecture books", "61 architectural ebooks - (malestrom)",
}
```

Or override per-run:

```bash
python scripts/phase2_dedup.py --source LIB --plan-csv plan.csv \
                                --penalty-folder "inbox" \
                                --penalty-folder "to_sort"
```

## 5. Coherent project archives (Phase 1)

If your library contains coherent project folders that mix CAD + PDFs + Word docs (e.g., an architect's project package), you don't want Phase 1 splitting them across `_non_books/cad/`, `_non_books/coursework/`, etc. Tell Phase 1 to treat them as atomic units:

```bash
python scripts/phase1_triage.py --source LIB --plan-csv plan.csv \
  --whole-folder-move "200 architecture books/Siza_Project=_non_books/projects/Siza_Project" \
  --whole-folder-move "Architectural Drawings/SmithProject=_non_books/projects/SmithProject"
```

The format is `<source-relpath>=<destination-relpath>`. The entire source folder moves to the destination, preserving internal structure.

## 6. Different OCR engine

The pipeline calls `ocrmypdf`, which uses Tesseract by default. If you want to swap in PaddleOCR or another engine, you'd write a wrapper script that exposes the same `--skip-text --output-type pdf input.pdf output.pdf` interface, then pass it to Phase 4/4.5 via `--ocrmypdf "/path/to/your_wrapper.sh"`.

## 7. Output filename pattern (Phase 9)

Phase 9 names files as `<Author> - <Title>.<ext>`. To change, edit the relevant lines in `phase9_export_categories.py`:

```python
name = sanitize_filename(f"{authors} - {title}", 180) + ext
# Or:
name = sanitize_filename(f"{title} ({year}) - {authors}", 180) + ext
```

For year-aware filenames you'd need to also fetch `pubdate` from `calibredb_list` and parse out the year — not currently included to keep the script simple.
