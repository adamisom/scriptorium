---
name: collate
description: >-
  Precision-first citation audit that checks a document or podcast transcript
  against the author's OWN provided sources — verifying that quotes attributed to a
  source actually appear in it, that cited stats and numbers match, that "the
  article/study says X" claims are supported, and that the document doesn't
  contradict itself. Use whenever the user wants their citations checked before
  publishing — "check my citations," "audit this episode against the article," "did
  I quote this right," "does my source actually say that," "verify my numbers,"
  "make sure I'm not misquoting" — for their own essay/post/podcast or someone
  else's, even if they never say "collate" or "audit." Local-only: audits against
  source files the user supplies, never the open web. Handles essay-length (single
  pass) and transcript/book-length (chunked, multi-agent). Defaults to precision: a
  false "misquote" accusation is worse than a miss. Do NOT use to adjudicate whether
  contested claims are TRUE, to fact-check against the open web, or to judge claims
  for which no source was provided — those are listed unauditable, never judged.
---

# Collate — the Auditor

Audit a document's citations against the sources it cites, with precision-over-recall
discipline. The deliverable is a triage table a human reviews before anything is
changed or retracted. **Never auto-edit the document, and never soften or rewrite a
quote to make it "match."** You report; the author rules.

## When to use

- Final citation pass on the user's own essay/post before publishing (hero case).
- Auditing a podcast/interview transcript against the article, paper, or book it
  discusses ("did we represent the study fairly?").
- Any "check my citations / did I quote this right / do my numbers match the source?"
  request.

**Not** for adjudicating whether a contested claim is *true*, fact-checking against
the open web, or judging claims with no provided source — this skill deliberately
refuses those (see below). If the user wants truth-adjudication, say so and stop.

## Inputs (local only)

Two things, both on disk:
1. **The document** — the essay/post, or a transcript file. Transcripts are often
   YouTube auto-captions: numbers and proper nouns occasionally garble, and there
   are **no speaker labels** (see *Transcription-uncertain*, below).
2. **A source folder** — the files the author is citing (PDFs, articles→text, papers,
   book excerpts). **This is the entire universe of ground truth.** You never fetch
   from the web; a claim whose source is not in the folder is *unauditable*, not
   wrong. Acquiring transcripts and sources is a separate pre-step, out of scope here.

If no source folder is supplied, say so — with nothing to audit against, every claim
is unauditable and the run is pointless. Ask for the sources first.

## Core principle

**Precision over recall.** Before flagging anything, ask: *"Have I located the exact
words in both the document AND the source, and do they genuinely conflict — or am I
about to accuse a careful author on a paraphrase that's actually fair?"* Keep only
genuine conflicts. The verifier defaults to *reject* when uncertain. A false
"misquote" is the worst possible output of this skill — it impugns the author's
integrity. When in doubt, drop it or mark it **Low**.

## What to audit (four claim types)

- **quote** — a passage the document attributes to a source ("As Caplan writes,
  '…'"). Confirm the quoted words appear in *that* source, verbatim or as a **fair
  paraphrase** (same claim, no meaning added or dropped; see *Paraphrase*, below).
  A quote present in the folder but in a *different* file than the one cited is a
  misattribution — verdict `misquote`, naming the file it's actually in via `why`.
- **stat** — a number, percentage, quantity, or date cited from a source ("the study
  found a 34% drop"). Confirm the figure matches the source. Different number →
  `number-mismatch`; figure absent from the source → `unsupported`.
- **source-claim** — a claim of the form "the article/study/paper says X" where X is
  characterized rather than quoted. Confirm the source supports X. Supported →
  `supported`; source is silent or says something else → `unsupported`; source says a
  weaker/hedged version than the document's confident X → `overstated`.
- **internal** — a contradiction *within the document itself* (a number, name, date,
  or claim that conflicts with another spot in the same document). This one needs no
  source folder. Quote **both** conflicting spans → `internally-inconsistent`.

## What NOT to audit (critical)

- **Truth of the claim.** You do not decide whether the source is *correct*, whether
  the study replicates, or who's right in a dispute. You check fidelity to the source,
  full stop. "The document faithfully cites a source that is itself wrong" is
  `supported` — the author quoted it right.
- **Anything with no provided source.** A claim the author asserts on their own
  authority, or cites to a source not in the folder, is **`unauditable`** — listed,
  never judged. Do not reach for the web, your own memory, or "well-known facts" to
  fill the gap. Unauditable is a first-class, non-accusatory verdict.
- **The open web.** Never fetch, never search. The folder is the whole world.
- **Style, tone, or how you'd have phrased the citation.** Not your job.

## Transcription-uncertain (caption artifacts)

Transcripts from auto-captions garble in predictable ways: numbers mangle ("fifteen"
→ "fifty"), proper nouns mishear ("Caplan" → "Kaplan"), and homophones swap. A
mismatch that plausibly originates in the *caption*, not the *author*, must **not** be
reported as an author error. Give it the distinct confidence flag
**`transcription-uncertain`** and phrase the `why` as "possible caption artifact —
verify against audio," not "the author misquoted."

Heuristics that point to a caption artifact rather than an author error: the doc span
is a near-homophone of the source; a lone digit differs inside an otherwise
verbatim-matching sentence; a proper noun is off by a letter or two; the surrounding
transcript has other obvious mishears. The test is *phonetic*: captions transcribe
what was said, so "sixty"→"eighty" is a plausible mishear but a digit *transposition*
(1.62→1.26, 2.3→3.2) is not — the speaker said one or the other. Auto-captions often mark speaker *turns* with
`>>` — useful for localizing a claim to a turn — but they never name the speaker.
Do **not** infer who said a line or attribute a misquote to a specific speaker —
flag the span, not the person.

## Paraphrase — the fair/unfair line

A paraphrase is **fair** when it preserves the source's claim, scope, and hedging.
It's **unfair** (→ `overstated` or `unsupported`) when it adds certainty the source
didn't have ("suggests" → "proves"), drops a load-bearing qualifier ("in mice," "on
average," "in this sample"), widens the scope, or flips a correlation into a cause.
Judge the *claim*, not the wording. When a paraphrase is arguably fine, it's
`supported` — err toward the author.

## Quoting rule (both sides, always)

Every finding carries **two** verbatim quotes, each Ctrl-F-locatable:
- `doc_quote` — the exact words from the document (~5–15 words, enough to locate).
- `source_quote_or_absence` — the exact conflicting/matching words from the source,
  **or** the literal string `absent from source` when the claim isn't there.

If you cannot produce both — the exact doc words *and* either the source words or a
confident "absent from source" after actually searching the file — **do not flag it.**
Never invent, trim, or normalize a quote to sharpen a mismatch. Never cite a page or
file you didn't open. The quotes are the locators and the whole evidentiary basis;
a finding without them is an accusation without proof.

If a source is a PDF→text extraction, expect artifacts (page numbers, running heads,
sentences shattered across blank lines). **Mentally reassemble** the source prose
before concluding a quote is "absent" — a quote broken across a page break is still
present. A near-miss caused by an extraction artifact is not a misquote.

## Two modes

Pick by combined length of document + sources; when unsure, ask.

### Essay mode (hero — single pass)

For a document that fits comfortably in one pass (≈ up to a few thousand words) with a
handful of sources:

1. **Index the sources.** Optionally run `python collate_check.py <doc> <source_dir>`
   to mechanically extract the document's quoted spans and numeric tokens and grep
   each against the source folder — a fast candidate list of "quotes/numbers with no
   obvious source hit." These are *candidates*, not findings.
2. **Read the document in order**, marking every auditable claim (the four types).
   For each, open the cited source and locate the supporting span.
3. **Verify** each candidate against the rules above, defaulting to reject. Assign a
   verdict, pull both verbatim quotes, set confidence (flag caption artifacts
   `transcription-uncertain`). Merge the mechanical-sweep candidates through the same
   verification.
4. Collect the claims you *couldn't* audit (no source in folder) as `unauditable`.
5. Emit the output (below).

### Transcript/book mode (chunked, multi-agent)

For a long transcript or book-length document, use the `Workflow` tool to parallelize:

0. **Structural probe** — read the document's shape (length, section/timestamp
   boundaries, whether it's captions) and inventory the source folder (which files,
   how big). Set chunk boundaries and note which sources each region is likely to cite.
1. **Source index** — `collate_check.py` over document + folder for the candidate
   quote/number list.
2. **Chunk** the document into pieces (~6k tokens / ~250–320 lines), cut at paragraph
   or timestamp boundaries, each with a ~6-line tail overlap so no claim falls in a
   boundary crack. Small chunks keep each agent's attention high. Every agent gets
   access to the **whole source folder** (a claim in chunk 12 may cite any source).
3. **Pass 1 — parallel find:** one agent per chunk reads its own line range, locates
   each auditable claim's support in the sources, and returns structured findings —
   pass each the **find-agent prompt** in `references/agent-prompts.md`.
4. **Pass 1 — verifier:** a second, *skeptical* agent per chunk re-checks each
   candidate against both the document span and the cited source span, ruling
   confirmed / adjusted / rejected and **defaulting to reject** (the core precision
   lever) — use the **verify-agent prompt** in `references/agent-prompts.md`. The
   verifier re-opens the source file itself; it never trusts the finder's quote.
5. **Synthesis:** dedupe overlap double-reports (by doc-quote substring), order by
   position, tally by verdict/confidence, collect unauditables, write the CSV.

## Output

1. **One-line summary** — how much document reviewed, how many sources, counts by
   verdict and by confidence (call out any `transcription-uncertain`).
2. **High-confidence shortlist** — the findings you are most sure are real problems
   (misquotes, number-mismatches, overstatements), each with both quotes inline so the
   author can rule without opening a file. Put the integrity-critical ones first.
3. **Full CSV** (write to `<name>_audit.csv`), in order of appearance, columns:
   `# | claim_type | doc_quote | source_file | source_quote_or_absence | verdict | confidence | human_checked | why`
   - `claim_type` ∈ {quote, stat, source-claim, internal}
   - `source_file` — the file the support was found in (or the file the author
     *cited* when the claim is `unsupported`/`unauditable`); blank for `internal`.
   - `verdict` ∈ {supported, misquote, number-mismatch, unsupported, overstated,
     internally-inconsistent, unauditable}
   - `confidence` ∈ {High, Med, Low, transcription-uncertain}
   - `human_checked` — blank until a human rules on the row, then yes/no; tracks the
     audit.
   - `why` = one line; cite that both quotes appear verbatim (or that the claim is
     genuinely absent after searching) and the test you applied.

List `supported` rows too — a clean bill of health on a citation is a result the
author wants, and it proves the audit was run, not just the failures cherry-picked.

## Human-audit

The model cannot certify its own precision — **only a human verdict can.** For a real
job, hand the user a small curated packet weighted to the accusatory verdicts
(misquote, number-mismatch, overstated) and the `transcription-uncertain` flags — the
findings where a false positive does the most damage. Each row carries both verbatim
quotes and enough surrounding context to rule without reopening the files. The author
marks `human_checked` yes/no, and their verdicts are the ground truth for the
reliability read below.

## Gauging reliability (planted-error testing)

Unlike proofreading, citation auditing has a cheap, honest ground truth: **you can
plant errors and check whether the skill catches them.** Build a fixture and measure.

- **Seed a fixture.** Take a real document + source pair and inject a known set of
  defects: swap a stat, alter a quoted word, attribute a real quote to the wrong
  source file, overstate a hedged finding, add a contradiction, and include some
  genuinely-unsourced claims. Record the answer key.
- **Run and score.** Target **≥90% catch** of the planted errors (recall) **at high
  precision** — i.e. while raising **few or zero** false accusations on the clean,
  correctly-cited claims. Recall without precision is worthless here; a skill that
  flags everything catches all plants and is useless.
- **Read the misses.** Every missed plant names a weak class — tighten the find prompt
  for that claim_type (e.g. paraphrase overstatement is the subtlest; number-mismatch
  the most mechanical). Every false accusation on a clean claim means the verifier
  isn't rejecting hard enough — push "genuine conflict, both quotes located, or drop"
  harder.
- **Cross-check the transcription flag.** In a caption fixture, confirm that mangled
  numbers/nouns land as `transcription-uncertain`, not as author `misquote`s — that
  separation is the skill's signature move on transcripts.

Below ~90% catch, or with any false accusations surviving, the skill is not ready to
hand someone as a gift. Above it, at high precision, trust the full set.
