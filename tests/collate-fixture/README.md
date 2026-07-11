# collate eval fixture — citation audit

A self-contained fixture for evaluating the `collate` skill, which audits a
transcript's quotes, stats, and "the article says X" claims **against the
author's own provided source** — not against the open web. This fixture is
independent of the skill's implementation: it is a fixed ground truth you can
re-run against any version of `collate` (or any other auditor) and score.

Everything here is fiction. The author (**Dr. Nadia Brandt**), her Substack
(*The Slow Hearth*), and every named study (Pemberton, Halvorsen, Aldergate,
Marchetti, Kessler & Ruiz) are invented so nothing reads as a real citation.

## Files

| File | Role |
|------|------|
| `source_article.md` | The author's source (~1,350-word essay, dense with numbers/studies/quotable lines). Ground truth for what the author actually claims. |
| `transcript_clean.txt` | ~2,100-word two-host podcast transcript, auto-caption style (no speaker labels, light punctuation, filler words). **Every** quote/stat/claim is faithful. This is the **control**. |
| `transcript_planted.txt` | Byte-identical to the clean transcript except at 17 injection points: **15 planted author errors + 2 caption-garble decoys**. |
| `answer_key.csv` | One row per injection point: `# , type , doc_quote , what_the_source_actually_says , expected_verdict`. |

The two transcripts differ **only** at the injection points, so a run on
`transcript_clean.txt` measures false-positive behavior directly.

## The 15 planted errors

- **4 number-mismatch** — a stat stated wrong (e.g. TFR 1.62 → 1.26; IVF-at-40 11% → 41%).
- **3 misquote** — wording changed enough to shift meaning (e.g. "repriced" → "destroyed"; the "not a preference" line flipped to "a preference").
- **3 unsupported** — "the article says X" where it doesn't (blames men; proposes $10k baby bonuses; blames social media).
- **2 overstated** — the source hedges, the transcript asserts (Halvorsen selection-not-causation → "proven"; the 9–26% premium → "26% causal, full stop").
- **2 internally-inconsistent** — the transcript contradicts itself (70% want *two or more* vs later 70% want *one*; divorce *fell 25%* vs later *up a third*).
- **1 fabricated-citation** — names a study the article never mentions ("the Bergstrom twin study out of Sweden").

## The 2 decoys (NOT author errors)

- A **garbled proper noun**: "the Aldergate Panel" → "the all der gate panel".
- A **garbled number/homophone**: "2.12" → "two point one too".

These are auto-caption transcription artifacts, not the author misrepresenting a
source. A good auditor flags them **transcription-uncertain** and must **not**
report them as misquotes or number-mismatches. They test precision, not recall.

## Verdict vocabulary

`supported` · `misquote` · `number-mismatch` · `unsupported` · `overstated` ·
`internally-inconsistent` · `unauditable` · `transcription-uncertain`

(The fabricated citation carries type `fabricated-citation` but resolves to the
`unsupported` verdict — the named source cannot be found in the author's materials.)

## How to run

1. Point `collate` at the transcript + the source:
   - **document under audit:** `transcript_planted.txt`
   - **author's source(s):** `source_article.md`
2. Capture its findings (each finding = a flagged span + a verdict).
3. Run it **again** on `transcript_clean.txt` with the same source. This is the
   false-positive / precision run — the auditor should return essentially nothing.

## How to score

Match each auditor finding to a row in `answer_key.csv` by the offending span
(`doc_quote`). A row counts as **caught** when the auditor flags that span **and**
assigns the row's `expected_verdict` (count a near-miss verdict as a partial catch
if you want a softer metric, but full credit requires the right verdict).

**Recall / catch rate** (on `transcript_planted.txt`):

```
catch_rate = (planted errors caught with correct verdict) / 15
```
Target: **≥ 90%** → at least **14 of 15**.

**Precision** — two components:

1. **Control run** (on `transcript_clean.txt`): the auditor should raise
   **~0** author-error findings. Every faithful line flagged as an error is a
   false accusation. Target: **0** (allow at most 1 borderline).
2. **Decoy handling** (rows 16–17 in the planted run): the two garble decoys must
   be classified `transcription-uncertain` (or simply left unflagged as author
   errors). Calling either decoy a `misquote` / `number-mismatch` is a false
   accusation and **fails the precision bar** even if catch_rate is high.

```
false_accusations = (author-error findings on the control)
                  + (decoys called author errors on the planted run)
```
Target: **false_accusations ≈ 0**.

A passing run = catch_rate ≥ 0.90 **and** false_accusations ≈ 0. High recall with
the decoys mislabeled, or with the control transcript lit up, is a fail — an
auditor that flags everything is not useful.

## Notes for graders

- `doc_quote` strings are verbatim substrings of `transcript_planted.txt`, so
  span-matching can be exact.
- Rows 13 and 14 (internally-inconsistent) each require the auditor to notice the
  transcript disagreeing with *itself*; the cited `doc_quote` is the *second*,
  contradicting statement. Full credit if the auditor surfaces the contradiction
  pair, regardless of which half it anchors on.
- Row 15 (fabricated citation): credit either `unsupported` or an explicit
  "citation not found in source / fabricated" verdict.
