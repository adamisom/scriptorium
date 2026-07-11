#!/usr/bin/env python3
"""
extract_check.py — deterministic artifact detector for the Copyist skill.

The script PROPOSES; the skill DISPOSES. This flags *candidate* extraction
artifacts — the mechanical, objective ones a regex can find — and emits them for
the model to rule on. It never edits the text and never decides deletion: every
candidate is adjudicated downstream against the one question that governs the whole
skill — "is this objectively an artifact, or might it be the author's words?" —
defaulting to KEEP. Expect false positives; that is the design (a bare "I" line, a
repeated chapter title, a true hyphenated compound at a line end). The model reads
context and keeps what the regex cannot be sure about.

Detected categories:
- bare-number     a line that is only a page number (arabic or roman), possibly
                  dash-decorated ("- 12 -").
- running-head    a short line whose text repeats across the file (running
                  head/footer); ALL-CAPS repeats flagged at a lower threshold.
- timestamp       caption/transcript timestamps: SRT/WebVTT cue lines ("-->"),
                  standalone or leading [00:12:34] / (1:23) stamps.
- dup-line        a non-blank line identical to the previous non-blank line.
- hyphen-split    a line ending "word-" whose word continues on the next line
                  ("consti-\\ntution"); proposes the joined form.
- short-line-run  a run of very short lines (possible one-word-per-line shatter);
                  a hint for the model to re-flow — or to preserve if it is verse.

Usage:
    python extract_check.py INPUT.txt [-o candidates.csv]
    python extract_check.py INPUT.txt              # CSV to stdout

A summary is printed to stderr: total words, per-category counts, and the
"removal budget" — the number of words contained in the delete-proposed candidate
lines. That budget feeds the skill's integrity check: after cleaning, the words
lost should be accounted for by (roughly) this budget, not by vanished prose.

Line numbers are 1-based. Stdlib only.
"""

import argparse
import csv
import re
import sys
from collections import Counter

# --- patterns -------------------------------------------------------------

# A bare page number: only digits, optionally flanked by dashes/pipes/spaces.
BARE_ARABIC = re.compile(r"^\s*[-–—|]?\s*\d{1,4}\s*[-–—|]?\s*$")
# A bare roman numeral line (front-matter pagination). Note: many all-caps words
# are roman-only letters ("MIX", "DID"), so this is deliberately low-confidence.
BARE_ROMAN = re.compile(r"^\s*(?=[ivxlcdmIVXLCDM])[ivxlcdmIVXLCDM]{1,7}\s*$")

# SRT/WebVTT cue line, or a standalone / leading clock stamp.
CUE_LINE = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?[.,]?\d*\s*-->")
STANDALONE_STAMP = re.compile(r"^\s*[\[\(]?\d{1,2}:\d{2}(?::\d{2})?([.,]\d+)?[\]\)]?\s*$")
LEADING_STAMP = re.compile(r"^\s*[\[\(]\d{1,2}:\d{2}(?::\d{2})?([.,]\d+)?[\]\)]")

# A hyphenation split: a word broken at a line end. Capture the stem.
HYPHEN_END = re.compile(r"([A-Za-z]{2,})-\s*$")
LEADING_WORD = re.compile(r"^\s*([A-Za-z]+)")

WORD = re.compile(r"\b[\w'-]+\b")

# Tunables.
HEAD_MIN_REPEATS = 3        # a line repeated this many times is a running-head candidate
HEAD_CAPS_REPEATS = 2       # ALL-CAPS lines flagged at a lower threshold
HEAD_MAX_LEN = 60           # only short lines qualify as heads/footers
SHORT_LINE_MAXWORDS = 2     # a "short" line for shatter detection
SHORT_RUN_MIN = 4           # this many short lines in a row => a shatter-run hint


def norm(s):
    return re.sub(r"\s+", " ", s.strip()).casefold()


def is_capsish(s):
    letters = [c for c in s if c.isalpha()]
    return bool(letters) and all(c.isupper() for c in letters)


def wordcount(s):
    return len(WORD.findall(s))


def main():
    ap = argparse.ArgumentParser(description="Detect candidate extraction artifacts.")
    ap.add_argument("input", help="path to a UTF-8 text file")
    ap.add_argument("-o", "--out", help="CSV output path (default: stdout)")
    args = ap.parse_args()

    with open(args.input, "r", encoding="utf-8", errors="replace") as f:
        lines = f.read().split("\n")

    # Pass 1: tally normalized non-blank lines for running-head detection.
    norm_counts = Counter(norm(ln) for ln in lines if ln.strip())

    rows = []          # (line_no, category, text, proposed_action, note)
    prev_nonblank = None
    short_run = []     # accumulating (line_no) of a shatter run

    def flush_short_run():
        if len(short_run) >= SHORT_RUN_MIN:
            rows.append((short_run[0], "short-line-run",
                         "[%d short lines, L%d–L%d]" % (len(short_run), short_run[0], short_run[-1]),
                         "reflow", "possible one-word-per-line shatter — re-flow into "
                                   "prose, OR preserve verbatim if verse/list/address"))
        short_run.clear()

    for i, ln in enumerate(lines, 1):
        stripped = ln.strip()

        # --- shatter-run bookkeeping (blank lines break a run) ---
        if stripped and wordcount(stripped) <= SHORT_LINE_MAXWORDS and not stripped.endswith((".", "?", "!", ":")):
            short_run.append(i)
        else:
            flush_short_run()

        if not stripped:
            continue

        n = norm_counts[norm(ln)]
        flagged_as_head = False

        # --- bare page numbers ---
        if BARE_ARABIC.match(ln):
            rows.append((i, "bare-number", stripped, "delete", "standalone page number"))
        elif BARE_ROMAN.match(ln):
            rows.append((i, "bare-number", stripped, "review",
                         "roman-numeral line — page number OR a word/pronoun ('I'); verify"))

        # --- timestamps ---
        elif CUE_LINE.search(ln):
            rows.append((i, "timestamp", stripped, "delete", "SRT/WebVTT cue line"))
        elif STANDALONE_STAMP.match(ln):
            rows.append((i, "timestamp", stripped, "delete", "standalone caption timestamp"))
        elif LEADING_STAMP.match(ln):
            rows.append((i, "timestamp", stripped, "strip-prefix",
                         "leading timestamp — strip the stamp, KEEP the following text"))

        # --- running heads/footers (repeated short lines) ---
        elif len(stripped) <= HEAD_MAX_LEN and (
                n >= HEAD_MIN_REPEATS or (is_capsish(stripped) and n >= HEAD_CAPS_REPEATS)):
            flagged_as_head = True
            rows.append((i, "running-head", stripped, "delete",
                         "repeats %d× across file%s; verify it isn't a real heading"
                         % (n, ", ALL-CAPS" if is_capsish(stripped) else "")))

        # --- consecutive duplicate line ---
        if prev_nonblank is not None and norm(ln) == norm(prev_nonblank) and not flagged_as_head:
            rows.append((i, "dup-line", stripped, "delete",
                         "identical to previous non-blank line (L%d); could be an "
                         "intentional refrain" % prev_nonblank_no))

        # --- hyphenation split at line end ---
        m = HYPHEN_END.search(ln)
        if m:
            # find the next non-blank line's first word
            cont = None
            for j in range(i, len(lines)):
                if lines[j].strip():
                    cont = lines[j]
                    break
            if cont is not None:
                wm = LEADING_WORD.match(cont)
                if wm:
                    stem, tail = m.group(1), wm.group(1)
                    joined = stem + tail
                    upper = tail[:1].isupper()
                    rows.append((i, "hyphen-split", "%s- / %s" % (stem, tail), "join",
                                 "joins to '%s'%s — but KEEP the hyphen if it is a true "
                                 "compound (e.g. well-being)"
                                 % (joined, "; next word is capitalized, lower confidence" if upper else "")))

        prev_nonblank = ln
        prev_nonblank_no = i

    flush_short_run()
    rows.sort(key=lambda r: (r[0], r[1]))

    # --- write candidates ---
    out = open(args.out, "w", newline="", encoding="utf-8") if args.out else sys.stdout
    w = csv.writer(out)
    w.writerow(["#", "line", "category", "candidate_text", "proposed_action", "note"])
    for idx, (ln_no, cat, text, action, note) in enumerate(rows, 1):
        w.writerow([idx, ln_no, cat, text, action, note])
    if args.out:
        out.close()

    # --- summary + removal budget (to stderr) ---
    total_words = sum(wordcount(ln) for ln in lines)
    by_cat = Counter(r[1] for r in rows)
    delete_budget = sum(wordcount(r[2]) for r in rows if r[3] == "delete")
    print("--- extract_check summary ---", file=sys.stderr)
    print("lines: %d   words: %d   candidates: %d" % (len(lines), total_words, len(rows)),
          file=sys.stderr)
    for cat in sorted(by_cat):
        print("  %-14s %d" % (cat, by_cat[cat]), file=sys.stderr)
    print("removal budget (words in delete-proposed lines): ~%d" % delete_budget, file=sys.stderr)
    print("integrity check: cleaned word count should be ~%d–%d "
          "(original %d minus deletions); a larger drop means real prose was lost."
          % (max(0, total_words - delete_budget - by_cat.get("timestamp", 0) * 3),
             total_words, total_words), file=sys.stderr)
    if args.out:
        print("wrote %d candidate(s) to %s" % (len(rows), args.out), file=sys.stderr)


if __name__ == "__main__":
    main()
