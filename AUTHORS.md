# Authors and acknowledgments

## Author

**Dr. P. Akbari** — original author. Designed the pipeline by running it against a real 30 GB / 4,657-file architecture / urban-design / philosophy ebook library, then generalised the result for public release.

## Co-author / pair programmer

Built collaboratively with **Claude** (Anthropic's Claude Code agent) over a single multi-hour session. Claude wrote first drafts of the scripts under the author's direction, debugged them against real data, and produced the documentation. The author reviewed every phase, approved every dry-run, validated every output, and made all the substantive design decisions (taxonomy structure, safety model, when to use which tools, the OCR quality threshold, the rename policy, etc.).

This is the kind of work that's now possible with LLM pair-programming but still requires a human in the loop for judgment calls — which we noted in the safety documentation (`references/safety.md`).

## Dependencies and prior art

This project stands on the shoulders of:

- **[Calibre](https://calibre-ebook.com/)** by Kovid Goyal — the ebook catalog database and CLI we drive
- **[OCRmyPDF](https://github.com/ocrmypdf/OCRmyPDF)** — the OCR pipeline wrapper around Tesseract
- **[Tesseract](https://github.com/tesseract-ocr/tesseract)** — the OCR engine itself
- **[qpdf](https://github.com/qpdf/qpdf)** by Jay Berkenbilt — used to merge multi-PDF handbooks
- **[Ghostscript](https://www.ghostscript.com/)** — PDF rasterisation
- **[pypdf](https://github.com/py-pdf/pypdf)** — PDF parsing in Python

The closest existing project in this niche is **[na--/ebook-tools](https://github.com/na--/ebook-tools)** by `na--`. We learned a lot from reading its ISBN-extraction strategy, even though our pipeline goes broader. See README "Related projects" for an honest comparison.

## Contributors

(none yet — be the first! see `CONTRIBUTING.md`)

## How to cite

If you use this skill in academic work or want to credit it in a blog post:

> Akbari, P. and Claude (Anthropic), *ebook-library-organizer: a multi-phase pipeline for ebook library cleanup*, GitHub, 2026, https://github.com/Dr-P-Akbari/ebook-library-organizer.
