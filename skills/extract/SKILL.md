---
name: extract
description: >-
  Faithful cleanup of messy text extractions — turn PDF→text, OCR output, pasted
  e-book text, or caption/transcript dumps into clean, re-flowed prose. Use this
  whenever the source is full of extraction artifacts and the user wants the actual
  words back: "clean up this PDF text," "this OCR is a mess," "strip the page
  numbers," "fix the line breaks," "make this transcript readable," "re-flow this
  scanned chapter," "de-hyphenate this," even if they never say "extract" or
  "clean." It removes what is objectively NOT the author's words — page numbers,
  running heads/footers, sentences shattered across line breaks, hyphenation splits
  ("consti-\ntution"), TOC/index dumps, duplicated lines, caption timestamps — and
  re-flows the rest. Handles short docs (single pass) and book-length (chunked,
  multi-agent). FAITHFUL above all: it never rewrites, summarizes, corrects,
  paraphrases, modernizes, or "improves" the author's actual words. Do NOT use it to
  edit, condense, translate, or fix the writing — it deliberately refuses those.
---

# Extract — the Copyist

Take a messy text source and give back clean, faithful, re-flowed prose — the
author's words and nothing else. A copyist reproduces the text exactly; they only
strip away what the printing process, the scanner, or the extractor added. **Fidelity
over fluency.** When in doubt, keep the text and flag it.

This is the **upstream stage the other scriptorium skills want.** Clean text means
fewer extraction artifacts hiding real errors for the **Corrector** (proofread), and
reliable, Ctrl-F-locatable verbatim quotes for the **Illuminator** (inside-frame) and
any collation. Run this first; the downstream passes get sharper for free.

## When to use

- A PDF→text or OCR dump riddled with page numbers, running heads, and broken lines.
- Pasted e-book / Google-Books text that reflowed into garbage.
- A caption or transcript file (SRT/WebVTT/auto-captions) you want as readable prose.
- Any "clean this up so I can actually read/quote it" request.

**Not** for editing, rewriting, summarizing, condensing, translating, modernizing, or
fixing the author's grammar — this skill deliberately refuses those. Cleaning ≠
correcting. If the user wants the *writing* changed, say so and stop (a proofreading
pass is the Corrector's job, and it runs *after* this).

## Core principle

**Deletion precision — the mirror of the Corrector's precision-over-recall.** Before
removing anything, ask: *"Is this objectively an extraction artifact, or might it be
the author's words?"* Remove only the former. **Default to KEEP when uncertain, with a
flag.** A deleted line you cannot get back is worse than an artifact left in — the
downstream reader can ignore one stray page number, but cannot recover a paragraph you
guessed was boilerplate. Silent deletion is the cardinal sin; every judgment call
becomes a flagged passage, not a quiet cut.

## What it removes (artifact classes)

- **Page numbers** — standalone (`12`), dash-decorated (`- 12 -`), roman front-matter
  (`iv`), and inline ones the model can identify from context.
- **Running heads / footers** — the author name, book/chapter title, or section repeated
  atop or below every page.
- **Shattered sentences** — prose broken across line breaks, sometimes one word per
  line; re-flowed into continuous paragraphs.
- **Hyphenation splits** — words broken at a line end (`consti-\ntution` → `constitution`),
  joined — *unless* the hyphen is a true compound (`well-\nbeing` → `well-being`).
- **TOC / index dumps, copyright/front-matter boilerplate** — non-prose apparatus.
- **Duplicated lines** — the same line repeated by the extractor (not a deliberate refrain).
- **Caption timestamps & cue markers** — `[00:14:22]`, `00:14:25 --> 00:14:29`, speaker
  stamps — stripped, with the spoken text kept.

## What it never does (fidelity fence)

- Never rewrite, paraphrase, summarize, condense, or reorder the author's sentences.
- Never correct spelling, grammar, punctuation, or "obvious" typos — those are the
  Corrector's call, made *after* cleaning, and left visible until then. Preserve the
  author's spelling, dialect, archaic usage, and idiosyncrasies exactly.
- Never fill gaps, guess at illegible/`[???]` OCR, or invent text to bridge a break —
  preserve the damaged span verbatim and flag it.
- Never delete a passage you are not sure is an artifact. Keep + flag.

The only permitted transformations are **deletion of artifacts** and **re-flow of
whitespace/line breaks** (including de-hyphenation). Nothing else touches the words.

## The mechanical sweep — the script proposes, the skill disposes

Run `python extract_check.py <file>` to get a CSV of **candidate** artifacts. It is a
crude, instant, local detector for the objective cases a regex can find — bare page
numbers, running heads (short lines that repeat), timestamps/cue lines, consecutive
duplicate lines, hyphen-linebreak splits, and runs of very short lines (possible
shatter). Every row carries a `proposed_action` (`delete` / `join` / `strip-prefix` /
`reflow` / `review`) — a **proposal, not a verdict.** You adjudicate each against the
core principle; expect and reject false positives (a bare `I` line is the pronoun, a
repeated line may be a deliberate heading, a hyphen may be a true compound). The
script also prints a **removal budget** to stderr — the word count contained in the
delete-proposed lines — which feeds the integrity check below.

The script never edits the file and never decides deletion. Re-flow and every keep/cut
ruling are yours.

## Two modes

Pick by length; when unsure, ask.

### Single-pass mode (short docs — the common case)

For anything that fits comfortably in one pass (a chapter, an essay, a transcript,
≈ up to a few thousand words):

1. Run `python extract_check.py <file>` for the candidate sweep + removal budget.
2. Read the whole source in order. Rule on each candidate (keep/cut) and identify any
   artifacts the script missed (inline page numbers, TOC blocks, front-matter).
3. Re-flow the surviving prose: join shattered lines into paragraphs, de-hyphenate,
   collapse the artifact gaps — changing **only** whitespace and removing **only**
   ruled-out artifacts.
4. Write `<name>_clean.txt`, then run the integrity check and emit the report (below).

### Book mode (chunked, multi-agent)

For book-length input, use the `Workflow` tool to parallelize — same shape as the
Corrector's book mode:

0. **Structural probe** — read the file's shape (page rhythm, where heads/footers sit,
   artifact density, front/back matter) to set chunk boundaries and per-file instructions.
1. **Mechanical sweep** — `extract_check.py` over the whole file; note the global running-head
   strings so every chunk deletes the same ones consistently.
2. **Chunk** into ~250–320-line pieces cut at blank-line/paragraph boundaries, each with a
   **~6-line tail overlap** — critical here, so a sentence spanning a chunk boundary still
   re-flows correctly instead of breaking at the cut.
3. **Pass 1 — parallel clean:** one agent per chunk reads its own line range from disk,
   rules on candidates, and returns cleaned prose **plus** its flagged-passage list — use
   the **clean-agent prompt** in `references/agent-prompts.md`.
4. **Pass 1 — verify:** a second, skeptical agent per chunk re-reads the same lines against
   the cleaned output and catches (a) real prose wrongly deleted and (b) artifacts left in —
   defaulting to *restore* when a deletion is doubtful — using the **verify-agent prompt** there.
5. **Stitch:** concatenate cleaned chunks, dropping the duplicated overlap region (dedupe by
   matching the tail sentences), and merge any sentence split across the seam.
6. **Integrity check + report** over the stitched whole (below).

## Output

1. **Clean file** — `<name>_clean.txt`: the faithful, re-flowed prose. This is the deliverable.
2. **Report** — a short summary:
   - Which artifact classes were found and removed, with counts (e.g. "running heads ×38,
     page numbers ×41, hyphenation joins ×112, cue lines ×0").
   - **Flagged-passages list** — every preserved-but-suspicious span and every judgment
     call, quoted **verbatim** (~5–10 words, Ctrl-F-locatable in the *original*), with the
     ambiguity named ("kept — could be a real subheading, not a running head"; "kept the
     `well-being` hyphen — likely a true compound"; "preserved `[illegible]` OCR gap").
     The quote is the locator; never invent text or page numbers.
3. **Integrity check (run it and report the numbers):**
   - **Word count of author prose, before vs after.** Compare the cleaned word count to the
     original minus the script's removal budget. If the drop is *larger* than the artifacts
     account for, prose was lost — find where before shipping. Report both numbers and the
     delta, reconciled against the removed classes.
   - **Spot-check protocol.** Sample **N random paragraphs** (N ≈ 5, or ~10% for a book) of
     the clean output and verify each **verbatim** against the same passage in the original
     — same words, same order, same spelling, only whitespace/artifacts changed. Report
     which paragraphs you checked (locatable quotes) and that they matched. This is the
     model's own audit; a human can re-run it from the quotes.

## The one failure mode to fear

Not leaving an artifact in — that is cheap and visible. The failure is **silently
eating the author's words**: a paragraph mistaken for boilerplate, a sentence dropped
in a bad re-flow, a deliberate repetition deduped away, a hyphenated compound
mangled. The removal budget, the flagged-passages discipline, and the spot-check exist
to make that failure loud instead of silent. When the budget and the word-count delta
disagree, trust the words — investigate before you ship.
