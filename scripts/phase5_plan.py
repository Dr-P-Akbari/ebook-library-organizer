#!/usr/bin/env python
"""Phase 5 step 1 — build the Calibre import plan.

Walks the source library and assigns INITIAL tags to each book based on its
folder of origin. The output CSV is consumed by phase5_apply.py.

Default folder→tag rules
------------------------
The built-in defaults are intentionally minimal and generic — they match
folder names like "architecture", "philosophy", "fiction", "magazines"
to identically-named tags. They do NOT know about your specific library.

For real use, pass --tag-map mapping.json with your own mapping of
folder-of-origin → list-of-initial-tags. See examples/example_tag_map.json.

Folders not in the map fall back to using the folder name itself as the tag
(spaces converted to dashes). This means any reasonably-named source library
will get usable tags out of the box.

If you have a parent-of-subfolder pattern (e.g. "fiction/scifi/asimov"), the
script also picks up the second-level folder name as an additional tag.

Output: CSV with one row per book: relpath, ext, size_mb, tags (comma-sep).

Usage:
  python phase5_plan.py --source LIB --output plan.csv [--tag-map mapping.json]
"""
from __future__ import annotations
import argparse
import json
import os
import sys
from pathlib import Path

from common import BOOK_EXTS, set_utf8_stdout, write_csv

# Minimal, GENERIC defaults. These are intentionally short — the fallback
# (use the folder name itself as a tag) handles most real cases.
#
# To customise for your library, pass --tag-map your_map.json instead of editing
# this file. See examples/example_tag_map.json for the format.
DEFAULT_FOLDER_TAGS: dict[str, list[str]] = {
    # Top-level folders most libraries have:
    "fiction": ["fiction"],
    "non-fiction": ["non-fiction"],
    "nonfiction": ["non-fiction"],
    "architecture": ["architecture"],
    "philosophy": ["philosophy"],
    "history": ["history"],
    "science": ["science"],
    "math": ["math"],
    "engineering": ["engineering"],
    "reference": ["reference"],
    "manuals": ["reference", "manual"],
    "comics": ["comics"],
    "magazines": ["magazine"],
    "papers": ["academic-paper"],
    "articles": ["academic-paper"],
    "research": ["research"],
    "coursework": ["coursework"],
    "personal": ["personal"],
    "writing": ["personal", "writing"],
    "reading now": ["currently-reading"],
    "reading-now": ["currently-reading"],
    "inbox": ["unsorted"],
    "to-sort": ["unsorted"],
    "to_sort": ["unsorted"],
}
SKIP_TOP = {"_recycle", "_non_books", "_to_review", ".calnotes"}

def tags_for(rel_path: str, folder_tags: dict[str, list[str]]) -> list[str]:
    parts = rel_path.split(os.sep)
    if len(parts) == 1:
        return ["uncategorized"]
    top = parts[0].lower()
    tags = list(folder_tags.get(top, []))
    if not tags:
        tags = [top.replace(" ", "-")]
    if len(parts) > 2:
        sub = parts[1].lower().replace(" ", "-")
        if sub and sub not in tags and not sub.startswith("."):
            tags.append(sub[:40])
    return tags

def main():
    set_utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--tag-map", default=None,
                   help="Optional JSON file with {folder_name_lowercase: [tags]} overrides")
    args = p.parse_args()

    folder_tags = dict(DEFAULT_FOLDER_TAGS)
    if args.tag_map:
        with open(args.tag_map, encoding="utf-8") as f:
            user_map = json.load(f)
        folder_tags.update({k.lower(): v for k, v in user_map.items()})

    source = Path(args.source)
    plan = []
    for dp, _, fn in os.walk(source):
        rel_dir = os.path.relpath(dp, source)
        if rel_dir != "." and rel_dir.split(os.sep)[0].lower() in {s.lower() for s in SKIP_TOP}:
            continue
        for f in fn:
            ext = Path(f).suffix.lower()
            if ext not in BOOK_EXTS:
                continue
            full = Path(dp) / f
            try:
                size = full.stat().st_size
            except OSError:
                continue
            rel = str(full.relative_to(source))
            plan.append({"relpath": rel, "ext": ext,
                         "size_mb": f"{size / 1024 / 1024:.2f}",
                         "tags": ", ".join(tags_for(rel, folder_tags))})

    write_csv(args.output, ["relpath", "ext", "size_mb", "tags"], plan)
    total_gb = sum(float(r["size_mb"]) for r in plan) / 1024
    print(f"Plan: {len(plan)} books, {total_gb:.2f} GB")
    print(f"Wrote: {args.output}")

    from collections import Counter
    cnt = Counter()
    for r in plan:
        for t in r["tags"].split(", "):
            if t:
                cnt[t] += 1
    print("\nBooks per tag (top 15):")
    for tag, n in cnt.most_common(15):
        print(f"  {n:>4}  {tag}")

if __name__ == "__main__":
    main()
