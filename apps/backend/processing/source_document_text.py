"""Bounded extraction of local Unicode text, HTML and standalone caption files."""

import codecs
import re

from .source_fetch import _PageParser


_TIMING = re.compile(
    r"(?P<start>(?:\d{2,}:)?\d{2}:\d{2}[.,]\d{3})\s+-->\s+"
    r"(?P<end>(?:\d{2,}:)?\d{2}:\d{2}[.,]\d{3})(?:[ \t]+.*)?"
)


_BLANK_LINES = re.compile(r"\n(?:[ \t]*\n)+")
_TIMING_START = re.compile(r"[ \t]*\d{2,}:\d{2}(?::\d{2})?[.,]\d+[ \t]*-->")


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


def _cue_groups(lines, *, vtt):
    """Recover timing boundaries in malformed blocks with missing separators."""
    first = 0
    previous_timing = None
    for index, line in enumerate(lines):
        if not _TIMING_START.match(line):
            continue
        if previous_timing is not None:
            start = index
            if index > previous_timing + 1 and lines[index - 1].strip().isdecimal():
                start -= 1
            elif vtt and index > previous_timing + 2:
                # WebVTT identifiers can be any line. With no separator, treat
                # the line above the timing as a possible identifier and report
                # partial because it could also be the preceding cue's last line.
                start -= 1
            yield lines[first:start], True
            first = start
        previous_timing = index
    yield lines[first:], False


def _caption_cue(lines, number):
    timing_index = 0 if "-->" in lines[0] else 1
    if timing_index >= len(lines):
        return None
    match = _TIMING.fullmatch(lines[timing_index].strip())
    if match is None:
        return None
    try:
        start = _seconds(match["start"])
        end = _seconds(match["end"])
    except ValueError:
        return None
    cue = "\n".join(lines[timing_index + 1 :]).strip()
    if not cue or end <= start:
        return None
    return {
        "text": cue,
        "locator": {"cue": number, "start_seconds": start, "end_seconds": end},
    }


def caption_parts(text, *, vtt, max_parts, clipped):
    """Parse SRT/WebVTT cues; incomplete or repaired captions are partial.

    Cue positions refer to the supplied caption file.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = _BLANK_LINES.split(text)
    if vtt:
        header, separator, _ = text.partition("\n")
        if not separator or not (
            header == "WEBVTT" or header.startswith(("WEBVTT ", "WEBVTT\t"))
        ):
            return "failed", []
        # The first block also contains any optional header metadata.
        blocks = blocks[1:]
    if clipped and blocks:
        # A truncated final block cannot establish a complete cue.
        blocks.pop()

    parts = []
    partial = clipped
    number = 0
    for block in blocks:
        if not block.strip():
            continue
        lines = block.strip().split("\n")
        if vtt and (
            lines[0] in {"NOTE", "STYLE", "REGION"}
            or lines[0].startswith(("NOTE ", "NOTE\t"))
        ):
            continue
        for group, repaired in _cue_groups(lines, vtt=vtt):
            number += 1
            part = _caption_cue(group, number)
            partial = partial or repaired or part is None
            if part is None:
                continue
            if len(parts) >= max_parts:
                return "partial", parts
            parts.append(part)
    return ("partial" if partial else "done"), parts
