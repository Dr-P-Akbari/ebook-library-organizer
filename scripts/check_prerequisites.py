#!/usr/bin/env python
"""Verify that all required tools are installed before running the pipeline.

Reports each tool with status (FOUND / MISSING) and the path or install hint.
Exits 0 if all required tools are available, 1 otherwise.

Usage:
  python check_prerequisites.py
  python check_prerequisites.py --calibre-install "C:/Program Files/Calibre2"
"""
import argparse
import importlib
import sys

from common import find_tools, set_utf8_stdout

REQUIRED_TOOLS = ["calibredb", "qpdf", "ocrmypdf", "tesseract", "ghostscript"]
REQUIRED_PYMODS = ["pypdf"]
OPTIONAL_PYMODS = ["pdfplumber", "isbnlib"]

INSTALL_HINTS = {
    "calibredb": "Install Calibre from https://calibre-ebook.com",
    "qpdf":       "winget install QPDF.QPDF   |   brew install qpdf   |   apt install qpdf",
    "ocrmypdf":   "pip install ocrmypdf",
    "tesseract":  "winget install UB-Mannheim.TesseractOCR   |   brew install tesseract   |   apt install tesseract-ocr",
    "ghostscript":"https://ghostscript.com/releases/   |   brew install ghostscript   |   apt install ghostscript",
    "pypdf":      "pip install pypdf",
    "pdfplumber": "pip install pdfplumber  (optional)",
    "isbnlib":    "pip install isbnlib  (optional)",
}


def main():
    set_utf8_stdout()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibre-install", help="Path to Calibre install dir (overrides PATH/env)")
    parser.add_argument("--qpdf-install", help="Path to qpdf bin dir (overrides PATH/env)")
    args = parser.parse_args()

    tools = find_tools(args.calibre_install, args.qpdf_install)
    status = {
        "calibredb":   tools.calibredb,
        "qpdf":        tools.qpdf,
        "ocrmypdf":    tools.ocrmypdf,
        "tesseract":   tools.tesseract,
        "ghostscript": tools.ghostscript,
    }
    missing_required = []

    print(f"\n{'TOOL':<14} {'STATUS':<8}  PATH / HINT")
    print("-" * 80)
    for name, path in status.items():
        if path and path.exists():
            print(f"{name:<14} {'FOUND':<8}  {path}")
        else:
            print(f"{name:<14} {'MISSING':<8}  → {INSTALL_HINTS.get(name, '')}")
            missing_required.append(name)

    print()
    print("Python modules:")
    for mod in REQUIRED_PYMODS + OPTIONAL_PYMODS:
        try:
            m = importlib.import_module(mod)
            ver = getattr(m, "__version__", "?")
            print(f"  {mod:<14} {'FOUND':<8}  v{ver}")
        except ImportError:
            opt = " (optional)" if mod in OPTIONAL_PYMODS else ""
            print(f"  {mod:<14} {'MISSING':<8}  → {INSTALL_HINTS.get(mod, '')}{opt}")
            if mod in REQUIRED_PYMODS:
                missing_required.append(mod)

    print()
    if missing_required:
        print(f"❌ Missing {len(missing_required)} required tool(s): {', '.join(missing_required)}")
        print("Install them and re-run this check before starting the pipeline.")
        sys.exit(1)
    else:
        print("✅ All required tools found. You're ready to run the pipeline.")


if __name__ == "__main__":
    main()
