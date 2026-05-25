# Using the skill with Claude Code

The whole point of packaging this as a Claude Code skill is that you don't have to remember the 14 script names and their `--source` / `--apply` / `--log-csv` flags. You describe the problem in natural language; Claude reads `SKILL.md` and drives the pipeline for you.

## Installing the skill

### Option 1 — personal install (recommended for trying it out)

```bash
git clone https://github.com/<your-fork-or-mine>/ebook-library-organizer ~/.claude/skills/ebook-library-organizer
```

That's it. Claude Code auto-discovers skills under `~/.claude/skills/` on startup.

### Option 2 — project-specific install

If you're cleaning up multiple libraries and want a per-project skill (e.g. your work library and your personal library have different rules):

```bash
mkdir -p .claude/skills
git clone https://github.com/<your-fork-or-mine>/ebook-library-organizer .claude/skills/ebook-library-organizer
```

### Option 3 — verify the skill is loaded

In Claude Code, type `/help` or just describe your library. If the skill is discovered, Claude will mention it or use it implicitly. You can also explicitly invoke it:

> Use the ebook-library-organizer skill to help me clean up `//NAS/share/books`.

## Conversation flow

Here's a real-ish session, condensed:

> **You:** I have a 40 GB ebook library on my NAS at `//Synology/books`. It's a complete mess — duplicates, scanned books I can't search, no metadata. Can you help me clean it up?

> **Claude:** *[skill triggers, reads SKILL.md]* Yes — there's a 9-phase pipeline for exactly this. Before I do anything, two quick questions:
> 1. Do you have a backup of `//Synology/books` somewhere else? If yes, where?
> 2. Where should the cleaned Calibre library live? I strongly recommend a local SSD (Calibre over SMB has known bugs).

> **You:** Backup is on an external drive. Local Calibre on `D:\Calibre Library` is fine.

> **Claude:** Great. First I'll check prerequisites:
> *[runs `check_prerequisites.py`]*
> All five required tools found. Now Phase 1 (triage): I'll do a dry-run first that lists every proposed move…
> *[runs `phase1_triage.py --source //Synology/books --plan-csv plan.csv`]*
> 1,318 files would move to `_non_books/` (CAD drawings, audio, etc.) or `_recycle/` (broken Calibre artefacts). 122 books have opaque filenames I've flagged for review. Want to see the plan?

… and so on, phase by phase, with you approving each step.

## Tips for the conversation

- **Be specific about paths.** `//NAS/share/books`, not "my library on the NAS." Claude needs the exact path.
- **Say "dry run first."** The skill defaults to dry-run, but reinforcing it removes any chance of confusion.
- **Ask for the plan CSV first, then approve.** Every `--apply` is preceded by a `--plan-csv` you can open in Excel.
- **Stop and resume freely.** Long phases (OCR especially) take hours. Tell Claude "Ctrl-C this, I'll come back tomorrow." The pipeline is resumable.
- **Customise the domain preset before Phase 8.** Tell Claude *"my library is mostly fiction"* or *"mostly medical textbooks"* — they'll guide you to copy the right preset or write a new one.

## Common follow-ups people ask

> **"Can you skip OCR?"**
Yes. OCR is optional. If your library is already searchable (i.e. the PDFs already have text layers), Phase 4 is a no-op.

> **"My library is small (~100 books). Is this overkill?"**
Probably. For 100 books, opening Calibre and doing it manually is faster than running the full pipeline. The pipeline pays off above ~500 books or when scanned books / handbook fragments are involved.

> **"How long does it take?"**
Reference run on 30 GB / 4,657 files:
- Phase 1 triage: 15 min
- Phase 2 dedup: 30-60 min (hashing over SMB is slow)
- Phase 3 handbook merge: 10 min
- Phase 4 OCR: 2-4 hours (the slow phase)
- Phase 4.5 quality audit + re-OCR: 30-60 min
- Phase 5 Calibre import + metadata fetch: 1 hour
- Phase 8 categorise: 5 min
- Phase 9 export: 30 min
- **Total: a working day, mostly unattended.** Plan to start in the morning, check in occasionally.

> **"What about my audiobooks?"**
This skill doesn't handle them. Move them out before running Phase 1, or let Phase 1 quarantine the `.mp3`/`.wav` files to `_non_books/audio/` and you can deal with them separately. AudioBookShelf is a good destination.

> **"My library is in a non-English language."**
Install the relevant Tesseract language pack (`tesseract-ocr-deu` for German, etc.) and pass `--language deu` to Phase 4/4.5. The category-rules preset will need to be rewritten for non-English author/title patterns.
