# Prerequisites

This pipeline depends on several external tools and Python libraries. None are commercial — all are free and open-source.

## Required external tools

### Calibre

The ebook catalog database and CLI. We use `calibredb` to manage the library and `fetch-ebook-metadata` for ISBN lookups.

- **Windows**: `winget install calibre.calibre` or download from https://calibre-ebook.com
- **macOS**: `brew install --cask calibre`
- **Linux**: `sudo apt install calibre` (or use the official binary installer for the latest version)

Verify: `calibredb --version` should print something like `calibredb 9.x`.

### Tesseract OCR

The OCR engine. `ocrmypdf` calls it under the hood.

- **Windows**: `winget install UB-Mannheim.TesseractOCR` (the UB-Mannheim build is the modern one)
- **macOS**: `brew install tesseract`
- **Linux**: `sudo apt install tesseract-ocr`

Verify: `tesseract --version` should print `tesseract 5.x` or higher.

For non-English books, install additional language packs. On Linux: `apt install tesseract-ocr-deu` (German), `-fra` (French), etc. On Windows, drop `.traineddata` files from https://github.com/tesseract-ocr/tessdata into `C:\Program Files\Tesseract-OCR\tessdata\`.

### Ghostscript

PDF rasterisation. Required by `ocrmypdf`.

- **Windows**: download installer from https://www.ghostscript.com/releases/gsdnld.html (AGPL release, free for personal use). winget does not have Ghostscript.
- **macOS**: `brew install ghostscript`
- **Linux**: `sudo apt install ghostscript`

Verify: `gs --version` (or `gswin64c --version` on Windows) should print `10.x`.

### qpdf

Used in Phase 3 to merge chapter PDFs.

- **Windows**: `winget install QPDF.QPDF`
- **macOS**: `brew install qpdf`
- **Linux**: `sudo apt install qpdf`

Verify: `qpdf --version` should print `qpdf 11.x` or higher.

## Required Python libraries

```bash
pip install ocrmypdf pypdf
```

- `ocrmypdf` — the OCR pipeline driver
- `pypdf` — reading PDF metadata and page text in our Python scripts

## Optional Python libraries

```bash
pip install pdfplumber isbnlib
```

- `pdfplumber` — alternative PDF reader, more robust on some malformed PDFs
- `isbnlib` — ISBN validation and lookup (we currently use simple regex + checksum, but isbnlib has richer features)

## Disk space

You'll need:
- **Source library** as-is (we add `_recycle/` and `_non_books/` quarantine folders inside it)
- **~2× source library** on local SSD for the Calibre working library (Phase 5)
- **~5 GB free on local SSD** for OCR scratch (Phase 4 copies books locally for fast OCR)
- **~1× source library** on NAS for the final category-folder export (Phase 9)

## Operating system notes

This pipeline was developed on Windows 10/11 against an SMB share. It should work on macOS and Linux too, with these caveats:

- File path separators are handled by `pathlib` everywhere, so cross-platform.
- The `winget` install commands obviously only apply to Windows.
- Tesseract language data location differs per platform — the `--language` flag works the same.
- `ocrmypdf --clean` requires the `unpaper` binary, which is missing on Windows by default but present in macOS/Linux package managers. Phase 4.5 deliberately omits `--clean` for cross-platform safety; add it back via `--extra-arg "--clean"` on Linux/macOS.

## CPU and RAM

OCR is CPU-bound. Recommended:
- **≥ 4 CPU cores** (any modern laptop)
- **8 GB RAM** for the OCR step
- **16+ GB RAM** if you want to run 4 books in parallel (the script default)
