#!/usr/bin/env python3
"""
collate_check.py — deterministic mechanical pre-pass for the `collate` citation audit.

A crude, instant, local stand-in for the model's own reading pass. It extracts the
document's quoted spans and numeric tokens, then greps each against the source folder
and reports the ones with NO plausible source hit. Every line of output is a CANDIDATE
for the model to verify — NOT a finding, NOT an accusation. Expect false positives
(a real quote the normalizer missed) and false negatives (a coincidental number match);
the model reading both the document and the sources is the real auditor. This just
narrows where it looks first.

Usage:
    python collate_check.py <doc> <source_dir>

Notes:
- Source files are read as-is. PDFs are SKIPPED with a warning — convert them to text
  first (the audit needs text anyway). Non-UTF-8 / binary files are skipped silently.
- Matching is fuzzy-normalized: case-folded, whitespace-collapsed, curly quotes made
  straight. For quotes we also try dropping a few leading/trailing words, so a quote
  broken by an ellipsis or trimmed at the edges still matches.
- Line numbers are 1-based, computed from byte offsets in the document.
"""

import os
import re
import sys

TEXT_EXTS = {".txt", ".md", ".markdown", ".text", ".rst", ".csv", ".tsv",
             ".html", ".htm", ".xml", ".json", ".vtt", ".srt", ""}
MIN_QUOTE_WORDS = 4        # ignore quoted scraps shorter than this
TRIM = 2                   # words to try dropping from each end of a quote (ellipses)

# Quoted spans: straight "..." and curly “...”. Newlines are allowed inside (quotes
# wrap across lines constantly, and we whitespace-collapse anyway), but the span is
# non-greedy and length-bounded so a stray quote mark can't swallow a paragraph.
# Single quotes are omitted (apostrophe collisions).
QUOTE = re.compile(r'"([^"]{1,400}?)"|“([^”]{1,400}?)”')

# Numeric tokens: an integer/decimal (optional thousands commas) optionally carrying a
# unit — percent sign or word, a decade "s", or an ordinal suffix. Captures "42%",
# "18 percent", "1,200", "3.4", "1940s", "42nd".
NUMBER = re.compile(r'\b\d[\d,]*(?:\.\d+)?(?:\s?%|\s?percent|st|nd|rd|th|s)?\b', re.I)


def normalize(s):
    """Case-fold, straighten curly quotes/apostrophes, collapse whitespace."""
    s = s.replace("“", '"').replace("”", '"')
    s = s.replace("‘", "'").replace("’", "'")
    s = s.lower()
    return re.sub(r"\s+", " ", s).strip()


def line_of(offset, line_starts):
    """1-based line number for a byte offset, via bisect over line-start offsets."""
    import bisect
    return bisect.bisect_right(line_starts, offset)


def load_sources(source_dir):
    """Return {relpath: normalized_text} for every text-like file; warn on PDFs."""
    sources = {}
    for root, _dirs, files in os.walk(source_dir):
        for name in sorted(files):
            path = os.path.join(root, name)
            rel = os.path.relpath(path, source_dir)
            ext = os.path.splitext(name)[1].lower()
            if ext == ".pdf":
                print("WARNING: skipping PDF %s — convert to text first "
                      "(e.g. pdftotext) so it can be audited." % rel, file=sys.stderr)
                continue
            if ext not in TEXT_EXTS:
                continue
            try:
                with open(path, "r", encoding="utf-8") as f:
                    raw = f.read()
            except (UnicodeDecodeError, OSError):
                continue  # binary or unreadable — skip silently
            if "\x00" in raw:
                continue
            sources[rel] = normalize(raw)
    return sources


def quote_hit(quote, sources):
    """True if the quote (or a lightly end-trimmed version) sits in any source."""
    words = normalize(quote).split()
    # Try the full needle, then progressively drop up to TRIM words off each end so an
    # ellipsis or an over-captured edge still matches the intact middle of the quote.
    for drop_front in range(TRIM + 1):
        for drop_back in range(TRIM + 1):
            sub = words[drop_front: len(words) - drop_back]
            if len(sub) < MIN_QUOTE_WORDS:
                continue
            needle = " ".join(sub)
            if any(needle in text for text in sources.values()):
                return True
    return False


def number_variants(token):
    """A small set of normalized forms so 42% matches '42 percent', '42', etc."""
    n = normalize(token)
    variants = {n, n.replace("%", " percent"), n.replace("%", "percent"),
                n.replace(" percent", "%").replace("percent", "%")}
    digits = re.match(r"[\d,]*(?:\.\d+)?", n)
    if digits and digits.group(0):
        variants.add(digits.group(0))          # bare number, no unit
    return {v.strip() for v in variants if v.strip()}


def number_hit(token, sources):
    """True if any normalized variant of the numeric token sits in any source."""
    variants = number_variants(token)
    return any(v in text for v in variants for text in sources.values())


def main():
    if len(sys.argv) != 3:
        print("usage: python collate_check.py <doc> <source_dir>", file=sys.stderr)
        sys.exit(2)
    doc_path, source_dir = sys.argv[1], sys.argv[2]

    with open(doc_path, "r", encoding="utf-8", errors="replace") as f:
        doc = f.read()

    line_starts = [0]
    for m in re.finditer(r"\n", doc):
        line_starts.append(m.end())

    sources = load_sources(source_dir)
    if not sources:
        print("No text-like source files found in %s — nothing to check against."
              % source_dir, file=sys.stderr)
        sys.exit(1)

    quote_candidates = []
    seen = set()
    for m in QUOTE.finditer(doc):
        span = m.group(1) if m.group(1) is not None else m.group(2)
        if len(span.split()) < MIN_QUOTE_WORDS:
            continue
        key = normalize(span)
        if key in seen:
            continue
        seen.add(key)
        if not quote_hit(span, sources):
            display = re.sub(r"\s+", " ", span).strip()
            quote_candidates.append((line_of(m.start(), line_starts), display))

    number_candidates = []
    for m in NUMBER.finditer(doc):
        token = m.group(0).strip()
        if not any(ch.isdigit() for ch in token):
            continue
        if not number_hit(token, sources):
            lo = max(0, m.start() - 40)
            hi = min(len(doc), m.end() + 40)
            context = re.sub(r"\s+", " ", doc[lo:hi]).strip()
            number_candidates.append((line_of(m.start(), line_starts), token, context))

    print("collate_check — CANDIDATES ONLY (verify each against the sources; not findings)")
    print("document : %s" % doc_path)
    print("sources  : %d text file(s) in %s" % (len(sources), source_dir))
    print()

    print("== Quoted spans with no plausible source hit (%d) ==" % len(quote_candidates))
    if not quote_candidates:
        print("  (none — every quote of >=%d words matched some source)" % MIN_QUOTE_WORDS)
    for ln, span in quote_candidates:
        print('  L%-5d "%s"' % (ln, span))
    print()

    print("== Numbers with no plausible source hit (%d) ==" % len(number_candidates))
    if not number_candidates:
        print("  (none — every numeric token matched some source)")
    for ln, token, context in number_candidates:
        print("  L%-5d %-10s … %s" % (ln, token, context))


if __name__ == "__main__":
    main()
