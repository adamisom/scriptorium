---
name: index
description: >-
  Precision-first indexing that turns a book or long document (clean text) into two
  local artifacts: a book_vocabulary block — the author's OWN coined, redefined, or
  load-bearing key terms, each with the author's definition (verbatim or tight
  paraphrase) and a Ctrl-F locator, formatted ready to paste into inside-frame's
  template — and a quote-bank of the document's most load-bearing verbatim quotes
  (theses, definitions, striking claims, memorable formulations), organized by
  theme/chapter, each with enough surrounding context to find via Ctrl-F. Use whenever
  the user wants a text's key terms or best quotes pulled before working with it —
  "index this book," "pull the key terms," "build me a quote bank," "make a
  concordance," "prep this book for inside-frame review," "what are the load-bearing
  quotes." Selectivity over completeness: ~8-15 terms and ~20-40 quotes per book,
  scaled by length — the cut is where the value is. Verbatim discipline: every quote
  appears exactly in the source; no invented text, page numbers, or chapter titles. Do
  NOT use to summarize, paraphrase for its own sake, give opinions, interpret, or
  produce any non-verbatim digest — it refuses those.
---

# Index — the Indexer

Turn a book or long document into two local artifacts: a `book_vocabulary` block and a
quote-bank. Both are pure selection-and-location — the author's own words, chosen and
pinned, never paraphrased into a digest and never editorialized. The value is in the
cut: what you leave out.

## When to use

- **Prep a text for an inside-frame review** — build the `book_vocabulary` block that
  skill currently makes the user hand-fill, and seed its `<evidence>` quote block.
- Build a **quote-bank / concordance** of a text's most load-bearing lines to fold into
  a second brain or commonplace book.
- Any "pull the key terms / best quotes / make me a concordance" request over a text
  the user hands you.

**Not** for summarizing, writing a paraphrased digest, interpreting, giving an opinion,
or producing anything non-verbatim — this skill deliberately refuses those. If the user
wants a summary or a take, say so and stop; if they want the inside-the-frame review
itself, that's `inside-frame`.

## What it feeds

inside-frame's `<book_vocabulary>` block **does the heaviest lifting** in that skill —
its own note says generic vocabulary is "exactly what makes an operating manual
collapse into generic advice." The Indexer builds that block from the text under
verbatim discipline, and a quote-bank that also seeds inside-frame's `<evidence>` block.
Coupled to the Illuminator, downstream of it in the pipeline.

## Input (local only)

One document on disk — a book or long doc, ideally clean text (a PDF→text extraction is
fine). Never the web; the file is the whole world. If the source is messy (shattered
sentences, running heads, OCR noise), clean it first (the Copyist, when it lands) —
until then, **mentally reassemble** prose broken across blank lines before quoting, and
never quote a page number or running head. The quote is the locator.

## Core principle — selectivity over completeness

**The cut is where the value is.** A quote-bank of 30 load-bearing quotes beats 300
highlights; a vocabulary of the 10 terms the author actually coins beats 40 domain
words. Every candidate must earn its slot against the budget — when torn, cut. This is
the same precision discipline proofread and collate run, pointed at *selection* rather
than at rejecting errors: over-collect, then be ruthless about what survives.

## Budget (scale by length; never pad to the number)

- **Vocabulary:** ~8–15 terms for a book, ~5–8 for an essay — matching what
  inside-frame's block expects. Fewer sharp terms beat a padded list.
- **Quotes:** ~20–40 for a book, ~10–20 for an essay. If a text only yields fifteen
  quotes that genuinely stand on their own, keep fifteen.

## What qualifies as vocabulary (and what doesn't)

**Qualifies** — a term the author *coins*, *redefines* against ordinary usage, or
*leans on* as load-bearing machinery. Tests: does the author define it, repeat it,
build on it? Would the downstream operating manual lose specificity if you paraphrased
it into plain language? If yes, it's vocabulary.

**Does not qualify** — generic domain words the author merely uses but did not coin or
redefine; ordinary jargon any book on the topic would use; proper nouns and names; a
vivid phrase that is really a *quote*, not a term (put it in the quote-bank). When a
term is borderline, it is probably generic — leave it out.

## What qualifies as a load-bearing quote

**Keep** — theses, the author's own definitions, the sharpest statements of a
framework, striking or heterodox claims, memorable formulations, the passages a serious
reader underlines and would cite. Each must **stand on its own out of context**.

**Cut** — supporting detail, examples that only illustrate a point already made,
throat-clearing, and anything whose value is subsumed by a stronger quote you've already
kept. **Dedupe hard:** one canonical statement of a claim, not three near-variants.

## Verbatim discipline (the quote is the locator)

Every quote, and every quoted definition, must appear **exactly** in the source — the
same rule as proofread and collate. Quote enough that a distinctive 5–10 word span
inside it locates the passage via Ctrl-F. If you cannot quote the exact words, do not
include it. **Never invent text, page numbers, or chapter titles.** Use a chapter or
section title only if it appears literally in the source; otherwise give the passage a
descriptive theme heading that is plainly *your* label, not a claim about the book's
structure. For a tight paraphrase of a definition (allowed only where verbatim wording
is scattered), still attach a verbatim locator span and mark it *(paraphrase)*.

## Two modes

Pick by length; when unsure, ask.

### Essay / short mode (single pass)

1. Read the whole text in order, slowly.
2. **Over-collect** candidate terms (with definition + locator) and candidate quotes
   (with locator + why) — generous recall now.
3. **Make the cut** to budget in one pass: reject generic terms, drop quotes subsumed by
   stronger ones, dedupe to one canonical quote per claim, rank the rest by
   load-bearingness and keep the top N.
4. Write the two files (formats below), then run the verbatim gate (`index_verify.py`).

### Book / long mode (chunked, multi-agent)

For book-length input, use the `Workflow` tool to parallelize extract, then a single
synthesis pass that enforces the budget. The synthesis pass is the product — **it must
reject most candidates.**

0. **Structural probe** — read the file's shape (chapter boundaries, paragraph
   structure, artifact density) to set chunk boundaries.
1. **Chunk** into section-aligned pieces (~6k tokens / ~250–320 lines), cut at paragraph
   boundaries with a ~6-line tail overlap so nothing falls in a boundary crack.
2. **Pass 1 — parallel extract:** one agent per chunk reads its own line range and
   returns *over-collected* candidates — deliberately generous; recall now, cut later.
   Use the extract-agent prompt below.
3. **Pass 2 — synthesis / selection:** a single agent (or you) receives every chunk's
   candidates, dedupes across chunks, and **ruthlessly cuts to budget** — one canonical
   quote per claim, terms only if coined/redefined/load-bearing, the rest ranked and
   truncated to N. Rejecting most candidates is the whole point of this pass. Use the
   synthesis-agent prompt below.
4. **Verbatim gate:** run `index_verify.py` over the written quote-bank; repair or cut
   anything not found exactly.

**Extract-agent prompt (one per chunk):**

```
ROLE — You are indexing a chunk of a book for two artifacts: a key-term glossary and a
quote-bank. OVER-COLLECT candidates; a later synthesis pass makes the cut. Recall now.

READ lines {start}–{end} of `{file}` from disk, in order. The text may be a PDF→text
extraction: mentally reassemble sentences shattered across blank lines, and IGNORE
artifacts (page numbers, running heads, TOC) — never quote them.

COLLECT, from THIS chunk only:
- Candidate TERMS the author coins, redefines against ordinary usage, or leans on as
  load-bearing machinery — NOT generic domain words the author merely uses. For each:
  the term verbatim, the author's definition (verbatim span, or tight paraphrase marked
  (paraphrase)), and a distinctive 5–10 word verbatim locator span.
- Candidate QUOTES that are load-bearing: theses, definitions, sharpest framework
  statements, striking/heterodox claims, memorable formulations — passages that stand on
  their own out of context. For each: the verbatim quote, a verbatim locator span, the
  chapter/section title ONLY if it literally appears in the text, and a one-line why
  (thesis / definition / striking claim).

VERBATIM — every quoted span must appear EXACTLY in the source. If you cannot quote the
exact words, drop the candidate. Never invent text, page numbers, or chapter titles.

RETURN structured candidates: terms[] and quotes[] as specified above.
```

**Synthesis-agent prompt (runs once, over all chunks' candidates):**

```
ROLE — You are the selection pass. You receive over-collected term and quote candidates
from every chunk of a book. Your job is the CUT: reject most of them. Selectivity over
completeness — the value is in what you leave out.

TERMS → keep ~8–15 (or ~5–8 for an essay). Drop any that are generic domain words rather
than coined/redefined/load-bearing. Merge duplicates across chunks to one entry with the
best definition and locator.

QUOTES → keep ~20–40 (or ~10–20 for an essay). Dedupe hard: one canonical statement per
claim, never near-variants. Drop quotes subsumed by a stronger kept quote, and anything
that only illustrates a point already carried. Rank the rest by load-bearingness and
truncate to budget. Organize the survivors by theme/chapter — use a chapter title only
if it literally appears in the source, else a descriptive theme heading that is plainly
your own label.

Do NOT alter any quoted span — verbatim is preserved exactly as extracted. If you doubt a
span is verbatim, drop it.

RETURN the two artifacts in the output formats the skill specifies.
```

## Output

Two files, plus a one-line summary (how much read; term count; quote count; roughly how
many candidates were cut).

### `<name>_vocabulary.md` — ready to paste into inside-frame

The complete `<book_vocabulary>` element, so it drops straight in over the placeholder
block in inside-frame's template:

```
<book_vocabulary>
The authors' own key terms, verbatim, each with the authors' definition and a Ctrl-F
locator. Engage with this terminology rather than paraphrasing it into generic
language; if any term below does not appear in the source as given, flag it.

- **term (verbatim)** — definition: "…verbatim definition span…" — locator:
  "…distinctive 5–10 word verbatim phrase…" (ch. N, only if the title is in the text)
- **next term** — definition (paraphrase): …tight paraphrase… — locator:
  "…verbatim span…"
</book_vocabulary>
```

### `<name>_quotes.md` — the quote-bank

```
# <name> — quote bank

<N> load-bearing quotes from <source>, organized by theme. Each is verbatim; a
distinctive span inside it locates the passage via Ctrl-F. ~<M> candidates considered,
<N> kept.

## <Chapter title if it appears literally in the source, else a descriptive theme>

> "…verbatim quote, long enough that a 5–10 word span inside it is Ctrl-F findable…"
— locator: "…distinctive span…" · thesis

> "…next quote…"
— locator: "…" · definition
```

## Mechanical verify (run before handing over)

```
python skills/index/index_verify.py <name>_quotes.md <source>
```

`index_verify.py` extracts every blockquote from the quote-bank and checks it is an
exact substring of the source, after normalizing whitespace and typographic variants
(curly quotes, dashes, ellipses) on both sides. It exits nonzero if any quote is
missing. This is the mechanical guarantor of the verbatim rule (the analog of
proofread_check.py) — a `MISSING` result means a hallucinated, mistyped, or
artifact-shattered quote: **fix it or cut it.** The script checks *presence* only, never
selection or load-bearingness; that judgment stays with the model and the human.

## Limitations

- The vocabulary is only as good as the cut. Err toward fewer, sharper terms — a padded
  glossary is the failure mode that propagates into a generic operating manual.
- Selection is a judgment call with no ground truth; the verbatim gate certifies that
  what you kept is *real*, not that you kept the *right* things. A human should skim the
  cut.
- The Indexer selects and locates. It does not paraphrase for a digest, interpret, or
  opine — if a request wants that, it's the wrong skill.
