# Contributing

This project was developed in a single Claude Code session to rescue a real 30 GB / 4,657-file ebook library, then generalised so others could use it. Contributions are very welcome — especially:

## Easy contributions

- **Domain presets.** Drop a `category_rules_<domain>_preset.py` file in `examples/` for fiction, science, law, medicine, business, history, music, cookbooks, comics, manga, RPG sourcebooks, anything. Follow the format of `examples/category_rules_fiction_preset.py`.
- **Bug reports.** Open an issue with the failing command and log CSV. Per-phase logs make debugging tractable.
- **Documentation fixes.** README, references/*.md, anything unclear or wrong.

## Medium contributions

- **macOS / Linux compatibility.** The pipeline was developed on Windows against an SMB share. Most things should work on macOS/Linux but I haven't tested. PRs welcome with platform-specific fixes.
- **More format support.** Currently focused on PDF/EPUB/DJVU/CBR. EPUB metadata extraction, MOBI/AZW3 handling, and archive (.zip / .7z) unwrapping would all be useful.

## Larger contributions

- **Alternative OCR engines.** Tesseract is the default. PaddleOCR or Surya would give better results for non-Latin scripts (Arabic, Persian, Chinese, Hindi). A wrapper script that exposes the same `--skip-text --output-type pdf input.pdf output.pdf` interface as `ocrmypdf` could be plugged in via `--ocrmypdf /path/to/wrapper`.
- **Claude Code plugin packaging.** Adding `plugin.json` and packaging as a `.skill` archive for one-command install via `/plugin install`. Spec is still evolving — keep an eye on the [Claude Code docs](https://docs.claude.com/en/docs/claude-code).
- **Rollback scripts.** Each phase logs its operations to CSV. Writing companion `phaseN_rollback.py` scripts would let users undo a phase entirely. We never needed rollback in production but having the option would be nice.

## What's out of scope

- DRM removal (use the [DeDRM plugin](https://github.com/apprenticeharper/DeDRM_tools) for Calibre)
- Audiobook organisation (use [AudioBookShelf](https://github.com/advplyr/audiobookshelf))
- Comics-as-images (use [Komga](https://komga.org/) or [Kavita](https://www.kavitareader.com/))
- Watching a directory for new files (this is a one-shot pipeline, not a daemon)

## Code style

- Python 3.10+ syntax allowed (type hints with `|`, etc.)
- Use `pathlib.Path` for filesystem ops, not raw strings
- Every script must have a top-of-file docstring and `--help` via `argparse`
- Every script that mutates state must support **dry-run by default**, `--apply` to actually execute
- Log every applied operation to a CSV for rollback
- Per the safety principles in `references/safety.md` — never delete, always quarantine

## Running the test suite

There isn't one — the pipeline has been verified by running on a real 30 GB library and inspecting the result. If you contribute a domain preset, please include in the PR a short note describing your test corpus and what worked / didn't.

Future contribution: actual smoke tests under `tests/`.

## Questions / discussion

Open a GitHub Discussion. For specific bugs, open an Issue with the relevant log CSV attached.
