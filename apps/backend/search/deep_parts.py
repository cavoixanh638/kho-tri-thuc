"""Build searchable passages only from the current, visible note and its active extractions."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import batched
import math
import re

from django.conf import settings
from django.db.models import F, Q

from catalog.models import Item, Source
from processing.models import DerivedContent
from processing.read_knowledge import TRANSCRIPTS

from . import deep_encoder
from .deep_lexical import DeepDocument


# Use stable source boundaries before the encoder's token windows. Limit the
# excerpt scope so reranking a hit from the end of a file can actually see it.
_HEADING = re.compile(
    r"(?im)^[ \t]*(?:#{1,6}[ \t]+(?:[^\n]{1,160})|"
    r"(?:chương|phần|mục|điều)[ \t]+(?:\d+|[ivxlcdm]+)\b[^\n]{0,140}|"
    r"\d+(?:\.\d+){1,4}\.?[ \t]+[^\n]{1,130})[ \t]*$"
)
_SECTION_LIMIT = 900


@dataclass(frozen=True)
class Passage:
    text: str
    locator: dict
    provenance: dict

    def document(self, item):
        heading = self.locator.get("section", "")
        title = item.title if not heading else f"{item.title[:100]} {heading}".strip()
        return deep_encoder.EncoderDocument(item.id, title, self.text)


def _seconds(value):
    return type(value) in (int, float) and 0 <= value <= 1e9 and math.isfinite(value)


def _locator(raw):
    """Keep only presentation coordinates. Do not serialize a transcript or source metadata."""
    out = {}
    if raw.get("schema_version", 1) != 1:
        return out
    for name in ("page", "row", "block", "cue"):
        value = raw.get(name)
        if type(value) is int and 0 < value <= 2**31 - 1:
            out[name] = value
    for name in ("sheet", "section"):
        value = raw.get(name)
        if isinstance(value, str) and value.strip():
            out[name] = value.strip()[:160]
    start, end = raw.get("start_seconds"), raw.get("end_seconds")
    if _seconds(start) and "start_ms" not in raw and (end is None or (_seconds(end) and end >= start)):
        out["start_seconds"] = start
        if end is not None:
            out["end_seconds"] = end
    return out


def _pieces(text):
    """Prefer paragraph and sentence breaks; bound even an unbroken line."""
    start = 0
    while len(text) - start > _SECTION_LIMIT:
        limit = start + _SECTION_LIMIT
        stop = max(text.rfind(sep, start + 400, limit) for sep in ("\n", ". "))
        if stop < 0:
            stop = text.rfind(" ", start + 400, limit)
        stop = stop + 1 if stop >= 0 else limit
        yield text[start:stop].strip()
        start = stop
    yield text[start:].strip()


def _sections(text, locator, provenance, *, authored=False):
    start = 0
    loc = locator
    for heading in _HEADING.finditer(text):
        for piece in _pieces(text[start:heading.start()]):
            if piece:
                yield Passage(piece, loc, provenance)
        loc = {**locator, "section": heading.group().strip().lstrip("#").strip()[:160]}
        start = heading.start()
    if not authored or "section" in loc:
        for piece in _pieces(text[start:]):
            if piece:
                yield Passage(piece, loc, provenance)


def _transcript(rows, text):
    """Trust only ordered coordinates tied to the actual active transcript."""
    if not isinstance(rows, list) or not 0 < len(rows) <= 1000:
        return []
    spans = []
    offset = previous = 0
    for row in rows:
        if not isinstance(row, dict):
            return []
        start, end, body = row.get("start"), row.get("end"), row.get("text")
        if not (_seconds(start) and _seconds(end) and previous <= start <= end
                and isinstance(body, str) and body.strip()):
            return []
        pos = text.find(body, offset)
        if pos < 0:
            return []
        previous, offset = start, pos + len(body)
        spans.append((body, {"start_seconds": start, "end_seconds": end}))
    return spans


def _passages(row):
    raw = row.source_locator if isinstance(row.source_locator, dict) else {}
    provenance = {
        "derived_content_id": row.pk, "kind": row.kind, "input_hash": row.input_hash,
        "processor": row.processor, "processor_version": row.processor_version,
        "asset_id": str(row.asset_id) if row.asset_id else None,
    }
    if row.asset_id:
        provenance["asset_version"] = row.asset.content_version
    if type(raw.get("source_id")) is int:
        provenance["source_id"] = raw["source_id"]
    if row.kind in TRANSCRIPTS and raw.get("schema_version", 1) == 1:
        segments = _transcript(raw.get("segments"), row.text)
        if segments:
            for text, locator in segments:
                yield from _sections(text, locator, provenance)
            return
    yield from _sections(row.text, _locator(raw), provenance)


def passages_for(documents):
    """The caller passes the owner/group/deletion filtered snapshot, never request-supplied IDs."""
    groups = defaultdict(list)
    for doc in documents:
        if _HEADING.search(doc.note):
            groups[doc.id].extend(_sections(doc.note, {}, {}, authored=True))
    for keys in batched((doc.id for doc in documents), 500):
        rows = (DerivedContent.objects.filter(item_id__in=keys, status=DerivedContent.Status.ACTIVE,
                                              item__deleted_at__isnull=True)
                .exclude(text="").filter(Q(asset__isnull=True) |
                    (Q(asset__item_id=F("item_id"), asset__sha256=F("input_hash")) & ~Q(input_hash="")))
                .select_related("asset").order_by("item_id", "pk"))
        sources = None
        for row in rows.iterator(chunk_size=128):
            raw = row.source_locator if isinstance(row.source_locator, dict) else {}
            if not row.asset_id and "source_id" in raw:
                if type(raw["source_id"]) is not int:
                    continue
                if sources is None:
                    sources = {(source.item_id, source.pk): source for source in Source.objects.filter(item_id__in=keys)}
                source = sources.get((row.item_id, raw["source_id"]))
                if source is None or raw.get("source_url", source.original_url) != source.original_url:
                    continue
                metadata = source.metadata if isinstance(source.metadata, dict) else {}
                fetch = metadata.get("fetch")
                version = fetch.get("provenance") if isinstance(fetch, dict) else None
                current = version.get("body_sha256") if isinstance(version, dict) else None
                # A web extraction without a recorded body hash cannot be
                # tied to a known response. Other media can share this URL.
                if current and (row.kind == "web_text" or "body_sha256" in raw) and raw.get("body_sha256") != current:
                    continue
            groups[str(row.item_id)].extend(_passages(row))
    return {key: parts for key, parts in groups.items() if parts}


def prepare_parts(documents, *, require_disk=True):
    groups = passages_for(documents)
    return not groups or deep_encoder.prepare_passages(
        documents, groups, model_dir=settings.SEARCH_DEEP_MODEL_DIR,
        cache_dir=settings.SEARCH_DEEP_CACHE_DIR, require_disk=require_disk,
    )


def prepare_item_index(item_id, *, require_disk=True):
    """Read the latest committed version, including changes while the job was waiting."""
    row = Item.objects.filter(pk=item_id, deleted_at__isnull=True).values_list(
        "title", "note", "description").first()
    if row is None:
        return True
    docs = [DeepDocument(str(item_id), *row)]
    return deep_encoder.prepare_documents(
        docs, model_dir=settings.SEARCH_DEEP_MODEL_DIR,
        cache_dir=settings.SEARCH_DEEP_CACHE_DIR, require_disk=require_disk,
    ) and prepare_parts(docs, require_disk=require_disk)
