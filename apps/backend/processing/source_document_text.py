"""Bounded extraction of local Unicode text, HTML and standalone caption files."""

import codecs
import re

from .source_fetch import _PageParser


_TIMING = re.compile(
    r"(?P<start>(?:\d{2,}:)?\d{2}:\d{2}[.,]\d{3})\s+-->\s+"
    r"(?P<end>(?:\d{2,}:)?\d{2}:\d{2}[.,]\d{3})(?:[ \t]+.*)?"
)


def read_unicode(path, max_chars):
    # Read at most four bytes per character (plus a possible BOM and sentinel).
    # The sentinel indicates a byte limit, not an invalid final code point.
    limit = max_chars * 4 + 4
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    clipped = len(raw) > limit
    raw = raw[:limit]
    encoding = "utf-8-sig"
    if raw.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        encoding = "utf-32"
    elif raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encoding = "utf-16"
    decoder = codecs.getincrementaldecoder(encoding)(errors="strict")
    text = decoder.decode(raw, final=not clipped)
    return ("partial" if clipped or len(text) > max_chars else "done", text[:max_chars])


def html_parts(text):
    parser = _PageParser()
    parser.feed(text)
    parser.close()
    _, body = parser.result()
    return [{"text": body, "locator": {}}] if body else []


def _seconds(value):
    fields = value.replace(",", ".").split(":")
    hours = int(fields[0]) if len(fields) == 3 else 0
    minutes = int(fields[-2])
    seconds = float(fields[-1])
    if minutes >= 60 or seconds >= 60 or hours > 999:
        raise ValueError("invalid_caption_time")
    return round(hours * 3600 + minutes * 60 + seconds, 3)


def caption_parts(text, *, vtt, max_parts, clipped):
    """Parse a conservative SRT/WebVTT subset, never infer a media association.

    Cue positions are from the supplied subtitle file, not verified video seek.
    Invalid cues make the result partial (or unavailable if none are usable).
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if vtt:
        header, separator, text = text.partition("\n")
        if not separator or not (
            header == "WEBVTT" or header.startswith(("WEBVTT ", "WEBVTT\t"))
        ):
            return "failed", []
        # Skip optional header metadata up to the first blank line.
        if text and not text.startswith("\n"):
            _, separator, text = text.partition("\n\n")
            if not separator:
                return "not_available", []
    blocks = re.split(r"\n[ \t]*\n", text.strip())
    if clipped and blocks:
        # A truncated final block cannot establish a complete cue.
        blocks.pop()
    parts = []
    partial = clipped
    for number, block in enumerate(blocks, start=1):
        lines = block.splitlines()
        if not lines:
            continue
        if vtt and (
            lines[0] in {"NOTE", "STYLE", "REGION"}
            or lines[0].startswith(("NOTE ", "NOTE\t"))
        ):
            continue
        timing_index = 0 if "-->" in lines[0] else 1
        if timing_index >= len(lines):
            partial = True
            continue
        match = _TIMING.fullmatch(lines[timing_index].strip())
        if match is None:
            partial = True
            continue
        try:
            start = _seconds(match["start"])
            end = _seconds(match["end"])
        except ValueError:
            partial = True
            continue
        cue = "\n".join(lines[timing_index + 1 :]).strip()
        if not cue or end <= start:
            partial = True
            continue
        if len(parts) >= max_parts:
            partial = True
            break
        parts.append(
            {
                "text": cue,
                "locator": {
                    "cue": number,
                    "start_seconds": start,
                    "end_seconds": end,
                },
            }
        )
    return ("partial" if partial else "done"), parts
