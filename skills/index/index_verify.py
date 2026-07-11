#!/usr/bin/env python3
"""
index_verify.py — deterministic verbatim gate for the Indexer skill.

The Indexer's hardest constraint is that every quote it emits appears EXACTLY in
the source. This script is the mechanical guarantor of that rule (the analog of
proofread_check.py): it reads a quote-bank file, extracts every markdown
blockquote, and checks each against the source as an exact substring — after
normalizing whitespace and typographic variants (curly quotes, dashes, ellipses,
non-breaking spaces) on BOTH sides, so a faithful quote is not falsely flagged
over a smart-quote swap or a PDF->text reflow.

It does NOT judge selection, load-bearingness, or whether a term is real
vocabulary — only presence. A MISSING result means a quote is hallucinated,
mistyped, or shattered by an extraction artifact: fix it or cut it.

Usage:
    python index_verify.py QUOTES.md SOURCE.txt
    python index_verify.py QUOTES.md SOURCE.txt -q   # only report MISSING

Exit status: 0 if every quote is found verbatim; 1 if any is missing (so it can
gate a pipeline); 2 on usage/IO error.
"""

import argparse
import re
import sys

# Typographic variants -> ASCII, applied to quote and source alike. The concern is
# "does this passage exist in the text," not punctuation exactness, so normalizing
# these avoids false MISSES; it does not mask a genuinely different passage.
_TRANS = {
    0x2018: "'", 0x2019: "'", 0x201A: "'", 0x201B: "'",      # single curly quotes
    0x201C: '"', 0x201D: '"', 0x201E: '"', 0x201F: '"',      # double curly quotes
    0x2013: "-", 0x2014: "-", 0x2015: "-", 0x2011: "-",      # en/em/bar/nb hyphens
    0x2212: "-",                                              # minus sign
    0x2026: "...",                                            # horizontal ellipsis
    0x00A0: " ", 0x2007: " ", 0x202F: " ",                   # non-breaking spaces
    0xFEFF: "",                                              # BOM / zero-width nbsp
}


def norm(s):
    """Normalize typography and collapse all whitespace runs to single spaces."""
    return re.sub(r"\s+", " ", s.translate(_TRANS)).strip()


def strip_outer_quotes(s):
    """Drop one matching pair of outer quotes, if present (the quote-bank wraps
    verbatim spans in "..."; the source does not)."""
    if len(s) >= 2 and s[0] in "\"'" and s[-1] == s[0]:
        return s[1:-1].strip()
    return s


def extract_blockquotes(text):
    """Yield (first_line_number, joined_text) for each contiguous run of markdown
    blockquote lines (lines whose first non-space char is '>')."""
    cur, start = [], None
    for i, line in enumerate(text.splitlines(), 1):
        if re.match(r"\s*>", line):
            if start is None:
                start = i
            cur.append(re.sub(r"^\s*>\s?", "", line))
        elif cur:
            yield start, " ".join(cur)
            cur, start = [], None
    if cur:
        yield start, " ".join(cur)


def main():
    ap = argparse.ArgumentParser(description="Verbatim gate for an Indexer quote-bank.")
    ap.add_argument("quotes", help="the quote-bank markdown file (blockquotes)")
    ap.add_argument("source", help="the source text the quotes must appear in")
    ap.add_argument("-q", "--quiet", action="store_true",
                    help="print only MISSING rows")
    args = ap.parse_args()

    try:
        with open(args.quotes, encoding="utf-8", errors="replace") as f:
            quotes_text = f.read()
        with open(args.source, encoding="utf-8", errors="replace") as f:
            source_norm = norm(f.read())
    except OSError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2

    total = found = 0
    for lineno, raw in extract_blockquotes(quotes_text):
        q = norm(strip_outer_quotes(norm(raw)))
        if not q:
            continue
        total += 1
        ok = q in source_norm
        found += ok
        if ok and not args.quiet:
            print("  FOUND   (quotes L%d)  %s" % (lineno, _preview(q)))
        elif not ok:
            print("MISSING   (quotes L%d)  %s" % (lineno, _preview(q)))

    missing = total - found
    print("\n%d quote(s): %d found verbatim, %d MISSING" % (total, found, missing),
          file=sys.stderr)
    return 1 if missing else 0


def _preview(s, n=60):
    return (s[:n] + "…") if len(s) > n else s


if __name__ == "__main__":
    sys.exit(main())
