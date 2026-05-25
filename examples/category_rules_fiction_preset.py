"""Example category_rules preset for a FICTION library.

Drop this file in as `scripts/category_rules.py` (overwrite the default
architecture preset) to switch domains. Or import and merge from your own
rules file.

Coverage:
  - Genre tagging (sci-fi, fantasy, mystery, romance, literary, horror)
  - Era / period (golden-age, new-wave, contemporary)
  - Famous authors and their major series
  - Awards (Hugo, Nebula, Booker)

This is a STARTER preset. Expand it for your collection.
"""
import re

TITLE_RULES = [
    # ── Genre top-level ────────────────────────────────────────────────────
    (r"\bsci[- ]?fi\b|\bscience fiction\b", ["fiction.sci-fi"], "sci-fi"),
    (r"\bfantasy\b", ["fiction.fantasy"], "fantasy"),
    (r"\bmystery\b|\bthriller\b|\bnoir\b|\bdetective\b", ["fiction.mystery"], "mystery"),
    (r"\bromance\b", ["fiction.romance"], "romance"),
    (r"\bhorror\b", ["fiction.horror"], "horror"),
    (r"\bliterary fiction\b|\bliterature\b", ["fiction.literary"], "literary"),
    (r"\bhistorical fiction\b", ["fiction.historical"], "historical-fiction"),
    (r"\bdystop", ["fiction.dystopian"], "dystopian"),
    (r"\bcyberpunk\b", ["fiction.sci-fi.cyberpunk"], "cyberpunk"),
    (r"\bsteampunk\b", ["fiction.sci-fi.steampunk"], "steampunk"),
    (r"\bspace opera\b", ["fiction.sci-fi.space-opera"], "space-opera"),
    (r"\bsword (and|&) sorcery\b", ["fiction.fantasy.sword-sorcery"], "sword-sorcery"),
    (r"\burban fantasy\b", ["fiction.fantasy.urban"], "urban-fantasy"),
    (r"\bgrimdark\b", ["fiction.fantasy.grimdark"], "grimdark"),

    # ── Sci-fi authors and series ─────────────────────────────────────────
    (r"Isaac Asimov|Foundation Series|Robot Series",
     ["fiction.sci-fi.asimov", "fiction.sci-fi.golden-age"], "Asimov"),
    (r"Arthur C\.? Clarke|Space Odyssey|Rendezvous with Rama",
     ["fiction.sci-fi.clarke", "fiction.sci-fi.golden-age"], "Clarke"),
    (r"Robert A\.? Heinlein|Heinlein",
     ["fiction.sci-fi.heinlein", "fiction.sci-fi.golden-age"], "Heinlein"),
    (r"Philip K\.? Dick", ["fiction.sci-fi.dick"], "Dick"),
    (r"Ursula K\.? Le Guin|Earthsea",
     ["fiction.sci-fi.le-guin", "fiction.fantasy.le-guin"], "Le Guin"),
    (r"William Gibson|Neuromancer",
     ["fiction.sci-fi.gibson", "fiction.sci-fi.cyberpunk"], "Gibson"),
    (r"Iain M\.? Banks|Culture Series", ["fiction.sci-fi.banks"], "Banks"),
    (r"Liu Cixin|Three[- ]Body Problem", ["fiction.sci-fi.liu-cixin"], "Liu Cixin"),
    (r"Neal Stephenson", ["fiction.sci-fi.stephenson"], "Stephenson"),
    (r"Kim Stanley Robinson|Mars Trilogy",
     ["fiction.sci-fi.robinson", "fiction.sci-fi.hard"], "KSR"),

    # ── Fantasy authors and series ────────────────────────────────────────
    (r"J\.?R\.?R\.? Tolkien|Lord of the Rings|Hobbit|Silmarillion",
     ["fiction.fantasy.tolkien"], "Tolkien"),
    (r"George R\.?R\.? Martin|Song of Ice and Fire",
     ["fiction.fantasy.martin", "fiction.fantasy.grimdark"], "GRRM"),
    (r"Brandon Sanderson|Mistborn|Stormlight",
     ["fiction.fantasy.sanderson"], "Sanderson"),
    (r"Terry Pratchett|Discworld",
     ["fiction.fantasy.pratchett", "fiction.fantasy.comic"], "Pratchett"),
    (r"Robert Jordan|Wheel of Time", ["fiction.fantasy.jordan"], "Jordan"),
    (r"Patrick Rothfuss|Kingkiller", ["fiction.fantasy.rothfuss"], "Rothfuss"),

    # ── Mystery / thriller ────────────────────────────────────────────────
    (r"Agatha Christie|Hercule Poirot|Miss Marple",
     ["fiction.mystery.christie"], "Christie"),
    (r"Arthur Conan Doyle|Sherlock Holmes",
     ["fiction.mystery.holmes"], "Sherlock"),
    (r"Stephen King", ["fiction.horror.king"], "King"),
    (r"John le Carré|Tinker Tailor", ["fiction.thriller.lecarre"], "le Carré"),

    # ── Literary fiction ─────────────────────────────────────────────────
    (r"Haruki Murakami", ["fiction.literary.murakami"], "Murakami"),
    (r"Gabriel García Márquez|One Hundred Years of Solitude",
     ["fiction.literary.garcia-marquez"], "García Márquez"),
    (r"Salman Rushdie", ["fiction.literary.rushdie"], "Rushdie"),
    (r"Toni Morrison", ["fiction.literary.morrison"], "Morrison"),
    (r"Margaret Atwood", ["fiction.literary.atwood", "fiction.dystopian"], "Atwood"),
    (r"David Foster Wallace", ["fiction.literary.dfw"], "DFW"),

    # ── Classics ──────────────────────────────────────────────────────────
    (r"Jane Austen", ["fiction.classics.austen"], "Austen"),
    (r"Charles Dickens", ["fiction.classics.dickens"], "Dickens"),
    (r"Leo Tolstoy|Anna Karenina|War and Peace", ["fiction.classics.tolstoy"], "Tolstoy"),
    (r"Fyodor Dostoevsky|Brothers Karamazov|Crime and Punishment",
     ["fiction.classics.dostoevsky"], "Dostoevsky"),

    # ── Awards (added as extra tags) ──────────────────────────────────────
    (r"Hugo Award|Hugo Winner", ["awards.hugo"], "Hugo"),
    (r"Nebula Award", ["awards.nebula"], "Nebula"),
    (r"Booker Prize|Booker Winner", ["awards.booker"], "Booker"),
    (r"Pulitzer", ["awards.pulitzer"], "Pulitzer"),
    (r"Nobel Prize in Literature", ["awards.nobel-literature"], "Nobel"),
]

# Fallback rules — if no TITLE_RULES match, promote flat folder-derived tags
# into the hierarchical namespace.
TAG_FALLBACKS: dict[str, list[str]] = {
    "fiction":     ["fiction"],
    "sci-fi":      ["fiction.sci-fi"],
    "fantasy":     ["fiction.fantasy"],
    "mystery":     ["fiction.mystery"],
    "romance":     ["fiction.romance"],
    "horror":      ["fiction.horror"],
    "thriller":    ["fiction.thriller"],
    "literary":    ["fiction.literary"],
    "classics":    ["fiction.classics"],
    "ya":          ["fiction.young-adult"],
    "non-fiction": ["non-fiction"],
}

PRESERVE_TAGS = {"_needs-review", "currently-reading", "favorite", "to-read"}

OFF_TOPIC_PATTERNS: list[str] = []  # Add patterns of titles likely from wrong metadata

_compiled_title_rules = [(re.compile(p, re.I), tags, why) for p, tags, why in TITLE_RULES]
_compiled_off_topic = [re.compile(p, re.I) for p in OFF_TOPIC_PATTERNS]


def categorize(book: dict) -> tuple[list[str], list[str]]:
    """Apply rules. Returns (new_tags_sorted, reasons)."""
    haystack = f"{book.get('title') or ''} | {book.get('authors') or ''}"
    new_tags: set[str] = set()
    reasons: list[str] = []
    for pat, tags, why in _compiled_title_rules:
        if pat.search(haystack):
            new_tags.update(tags)
            reasons.append(why)
    cur = book.get("tags") or []
    for t in cur:
        if t in TAG_FALLBACKS:
            for nt in TAG_FALLBACKS[t]:
                if not any(x.startswith(nt + ".") for x in new_tags):
                    new_tags.add(nt)
        if t in PRESERVE_TAGS:
            new_tags.add(t)
    for ot in _compiled_off_topic:
        if ot.search(haystack):
            new_tags.add("_needs-review")
            new_tags.add("uncategorized")
            reasons.append("likely wrong metadata")
    if not new_tags:
        new_tags.add("uncategorized")
    return sorted(new_tags), reasons
