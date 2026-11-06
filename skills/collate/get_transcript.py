#!/usr/bin/env python3
"""
get_transcript.py — acquire a podcast/YouTube episode transcript for the `collate`
citation-audit skill.

`collate` only consumes local files; this is the pre-step that makes them. Given a
YouTube URL or video id, it shells out to yt-dlp to pull English captions and the
video's metadata, then writes two files the audit reads:

    <out>/<id>.txt        cleaned plain-text transcript
    <out>/<id>.meta.md    title, channel, date, description, candidate_sources

The description usually names the article(s) an episode discusses, so every URL found
in it is extracted into candidate_sources — the audit's starting shortlist of what the
episode is actually citing.

Usage:
    python get_transcript.py <url-or-id> [--out DIR]     # default out = current dir

Only dependency beyond the stdlib is yt-dlp on PATH (assumed installed). Captions may
be manually authored ("en") or YouTube auto-generated ("en" / "en-orig"); manual wins
when both exist. Auto-captions are usable but garble numbers and proper nouns — the
summary says which kind you got so the auditor can weight quotes accordingly.
"""

import argparse
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

# Language codes we accept, in preference order. A manual "en" track beats everything.
# Among auto tracks, "en-orig" is YouTube's speech recognition on an English video, and
# download_captions asks for it on its own first: requesting "en.*" also pulls the
# translated "en" track, which is the one YouTube rate-limits (HTTP 429).
LANG_PREFERENCE = ["en", "en-US", "en-GB", "en-CA", "en-AU", "en-orig"]

# A VTT cue timing line, e.g. "00:01:23.400 --> 00:01:25.900 align:start position:0%".
TIMING = re.compile(r"(\d{2}):(\d{2}):(\d{2})[.,](\d{3})\s*-->")
# Inline markup: <c>, </c>, per-word <00:00:01.234> timing tags, <v Speaker> voices.
TAG = re.compile(r"<[^>]+>")
# A bare URL in free text. Trailing sentence punctuation is trimmed separately below.
URL = re.compile(r"https?://[^\s<>\"'\]\)]+", re.IGNORECASE)

PARAGRAPH_SECONDS = 30  # group flowing text into ~30s blocks for readability


def fail(msg, code=1):
    print("get_transcript: " + msg, file=sys.stderr)
    sys.exit(code)


def run_ytdlp(args, timeout=180):
    """Run yt-dlp, returning the CompletedProcess. Network/unknown-host failures and
    'video unavailable' both surface here as a non-zero return with stderr text."""
    try:
        return subprocess.run(
            ["yt-dlp", *args],
            capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        fail("yt-dlp timed out (network problem?) — try again.", 4)


def fetch_metadata(source):
    """Return the video's info dict via `yt-dlp -j`. This is also our first network
    touch, so it's where an unavailable video or a dead connection is reported."""
    proc = run_ytdlp(["-j", "--skip-download", "--no-playlist", source])
    if proc.returncode != 0:
        err = (proc.stderr or "").strip().splitlines()
        detail = err[-1] if err else "unknown error"
        fail("could not read video metadata — %s" % detail, 2)
    try:
        return json.loads(proc.stdout)
    except (json.JSONDecodeError, ValueError):
        fail("yt-dlp returned no parseable metadata for %r." % source, 2)


def lang_of(path):
    """Language code embedded in a yt-dlp subtitle filename: <id>.<lang>.vtt."""
    base = os.path.basename(path)
    parts = base.split(".")
    return parts[-2] if len(parts) >= 3 else ""


def pick_sub(paths):
    """Choose the best subtitle file: earliest match in LANG_PREFERENCE, else the
    first one yt-dlp happened to write."""
    def rank(p):
        lang = lang_of(p)
        return LANG_PREFERENCE.index(lang) if lang in LANG_PREFERENCE else len(LANG_PREFERENCE)
    return sorted(paths, key=rank)[0] if paths else None


def download_captions(source, tmpdir):
    """Download English captions into tmpdir. Try manually-authored subs first; fall
    back to auto-generated. Returns (vtt_path, is_auto) or (None, None) if none exist.
    If yt-dlp fails and no attempt produced a file, the download error is reported
    instead, so a rate limit isn't mistaken for a video with no captions.

    Filenames are forced to `%(id)s.<lang>.vtt`, so odd video titles can't produce odd
    filenames — the id is a stable [A-Za-z0-9_-] token."""
    outtmpl = os.path.join(tmpdir, "%(id)s.%(ext)s")
    errors = []

    def attempt(write_flag, langs):
        proc = run_ytdlp([write_flag, "--skip-download", "--no-playlist",
                          "--sub-format", "vtt", "--sub-langs", langs,
                          "-o", outtmpl, source])
        found = glob.glob(os.path.join(tmpdir, "*.vtt"))
        if proc.returncode != 0 and not found:
            lines = (proc.stderr or "").strip().splitlines()
            errors.append(next((l for l in reversed(lines) if l.startswith("ERROR")),
                               lines[-1] if lines else "unknown error"))
        return found

    manual = attempt("--write-subs", "en.*")
    if manual:
        return pick_sub(manual), False

    for langs in ("en-orig", "en.*"):
        auto = attempt("--write-auto-subs", langs)
        if auto:
            return pick_sub(auto), True

    if errors:
        hint = " YouTube is rate-limiting; wait and retry." if "429" in errors[-1] else ""
        fail("caption download failed — %s.%s" % (errors[-1], hint), 6)
    return None, None


def clean_vtt(raw):
    """Parse a WEBVTT blob into a list of (start_seconds, text_line).

    Strips the WEBVTT header, NOTE blocks, cue-index lines, timestamps, and all inline
    <...> markup. YouTube auto-captions roll each line up twice — it shows as the
    'previous' line at the top of one cue and again as the 'current' line — so we drop
    a line whenever it exactly repeats the line before it (the validated dedupe)."""
    entries = []
    current_start = 0.0
    for line in raw.splitlines():
        m = TIMING.search(line)
        if m:
            h, mm, s, ms = (int(g) for g in m.groups())
            current_start = h * 3600 + mm * 60 + s + ms / 1000.0
            continue
        # Strip real <...> markup first, then unescape entities — auto-captions
        # HTML-escape their ">>" speaker-turn markers as "&gt;&gt;".
        text = html.unescape(TAG.sub("", line)).strip()
        if not text:
            continue
        if text == "WEBVTT" or text.startswith(("Kind:", "Language:", "NOTE")):
            continue
        if text.isdigit():  # standalone cue-index number
            continue
        # Consecutive-duplicate dedupe (the auto-caption roll-up artifact).
        if entries and entries[-1][1] == text:
            continue
        entries.append((current_start, text))
    return entries


def to_paragraphs(entries):
    """Group cleaned lines into ~30s paragraphs of flowing text."""
    paras, buf, block = [], [], None
    for start, text in entries:
        idx = int(start // PARAGRAPH_SECONDS)
        if block is None:
            block = idx
        if idx != block and buf:
            paras.append(" ".join(buf))
            buf, block = [], idx
        buf.append(text)
    if buf:
        paras.append(" ".join(buf))
    return "\n\n".join(paras) + "\n"


def extract_urls(text):
    """Ordered, de-duplicated list of URLs in the description, trailing punctuation
    trimmed. These are the episode's likely cited sources."""
    seen, out = set(), []
    for raw in URL.findall(text or ""):
        u = raw.rstrip(".,);:]!?'\"")
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def format_date(yyyymmdd):
    if yyyymmdd and re.fullmatch(r"\d{8}", yyyymmdd):
        return "%s-%s-%s" % (yyyymmdd[:4], yyyymmdd[4:6], yyyymmdd[6:8])
    return yyyymmdd or "unknown"


def write_meta(path, info, sources):
    title = info.get("title") or "(untitled)"
    channel = info.get("channel") or info.get("uploader") or "(unknown channel)"
    date = format_date(info.get("upload_date"))
    description = info.get("description") or ""
    lines = [
        "# %s" % title,
        "",
        "- **Channel:** %s" % channel,
        "- **Upload date:** %s" % date,
        "- **Video id:** %s" % info.get("id", ""),
        "- **URL:** %s" % (info.get("webpage_url") or ""),
        "",
        "## candidate_sources",
        "",
    ]
    if sources:
        lines += ["- %s" % u for u in sources]
    else:
        lines.append("_(no URLs found in the description)_")
    lines += ["", "## Description", "", description.rstrip(), ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(
        description="Fetch a YouTube episode transcript + metadata for the collate skill.")
    ap.add_argument("source", help="YouTube URL or 11-character video id")
    ap.add_argument("--out", default=".", help="output directory (default: current dir)")
    args = ap.parse_args()

    if not shutil.which("yt-dlp"):
        fail("yt-dlp not found on PATH. Install it: `pip install yt-dlp` "
             "or `brew install yt-dlp`.", 3)

    os.makedirs(args.out, exist_ok=True)

    info = fetch_metadata(args.source)
    video_id = info.get("id") or "video"

    with tempfile.TemporaryDirectory() as tmp:
        vtt_path, is_auto = download_captions(args.source, tmp)
        if not vtt_path:
            fail("no English captions available for this video "
                 "(neither manual nor auto). Nothing to transcribe.", 5)
        with open(vtt_path, "r", encoding="utf-8", errors="replace") as f:
            raw = f.read()

    entries = clean_vtt(raw)
    transcript = to_paragraphs(entries)
    word_count = len(transcript.split())

    txt_path = os.path.join(args.out, "%s.txt" % video_id)
    meta_path = os.path.join(args.out, "%s.meta.md" % video_id)
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(transcript)

    sources = extract_urls(info.get("description"))
    write_meta(meta_path, info, sources)

    kind = "auto-generated" if is_auto else "manual"
    print("Wrote %s (%d words) and %s" % (txt_path, word_count, meta_path))
    print("Captions: %s (%s)" % (kind, lang_of(vtt_path)))
    print("candidate_sources found in description: %d" % len(sources))
    if is_auto:
        print("NOTE: auto-captions can garble numbers and proper nouns — "
              "verify any quoted figure or name against the audio before citing.")


if __name__ == "__main__":
    main()
