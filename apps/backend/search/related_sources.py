"""Bounded, local candidate retrieval for an explicit alternative search."""

import re
from dataclasses import asdict, replace
from functools import cache
from math import sqrt

from django.db import connection

from . import reranking
from .deep_sources import find_deep_sources
from .detail_ranking import candidate_order, rank_with_detail, source_host
from .queries import SEARCH_SQL, VISIBLE_ITEMS
from .recall import ENGLISH_QUESTION_WORDS, UNACCENTED_QUESTION_WORDS, recall_params
from .services import SearchHit, SearchPage, _hits_from_rows, _search_params
from .structured import digit_probes, lookup, normalize_query


PRIOR_DEPTH = 25
BROAD_DEPTH = 8
APP_DEPTH = 3

def _hostname_sql(field):
    # Match the host portion only. The canonical source URLs already use ASCII IDNA.
    return rf"""regexp_replace(
        rtrim(lower(substring(btrim({field})
            FROM '^(?:[Hh][Tt][Tt][Pp][Ss]?://)?([A-Za-z0-9.-]+)(?::[0-9]+)?(?:[/#?]|$)')), '.'),
        '^www\.', '')"""


_SOURCE_HOST = _hostname_sql("s.canonical_url")
DOCUMENTS_SQL = rf"""
WITH {VISIBLE_ITEMS}
SELECT i.id, left(i.title, 512), left(i.description, 8192), left(i.note, 8192),
       (SELECT left(s.canonical_url, 2048) FROM catalog_source s
        WHERE s.item_id = i.id AND {_SOURCE_HOST} = %(hostname)s::text
        ORDER BY s.id LIMIT 1)
FROM visible_items i WHERE i.id = ANY(%(candidate_ids)s::uuid[])
"""

DETAIL_HOST_SQL = rf"""
WITH {VISIBLE_ITEMS}
SELECT i.id, i.title FROM visible_items i
WHERE {_hostname_sql("i.title")} = %(hostname)s
   OR EXISTS (SELECT 1 FROM catalog_source s
       WHERE s.item_id = i.id AND {_SOURCE_HOST} = %(hostname)s)
ORDER BY i.id DESC LIMIT %(limit)s
"""


def _broader_probes(query):
    if terms := (recall_params(query) or {}).get("terms"):
        return terms
    words = re.findall(r"[^\W_]+", query.casefold())
    stop_words = UNACCENTED_QUESTION_WORDS | ENGLISH_QUESTION_WORDS
    return list(dict.fromkeys(word for word in words if word not in stop_words))[:24]


def _broader_hits(filters, query):
    params = _search_params(filters, query, None, PRIOR_DEPTH)
    probes, quoted, _ = lookup(query)
    if quoted:
        params["quote_pattern"], params["quote_fold"] = quoted
    elif probes:
        params["digit_probes"], params["indexed_digits"] = digit_probes(query)
    params["fts_probes"] = probes or _broader_probes(query)
    if not params["fts_probes"]:
        return ()
    params.update(page_size=PRIOR_DEPTH, substring=False, typo=False)
    with connection.cursor() as cursor:
        cursor.execute(SEARCH_SQL, params)
        return _hits_from_rows(cursor.fetchall())


def detail_hits(filters, detail):
    """Find additional scoped candidates from a detail, independently of the original query."""
    detail = normalize_query(detail)
    if not detail:
        return ()
    hostname = source_host(detail)
    if not hostname:
        return _broader_hits(filters, detail)
    with connection.cursor() as cursor:
        cursor.execute(DETAIL_HOST_SQL, {**asdict(filters), "hostname": hostname, "limit": PRIOR_DEPTH})
        return tuple(SearchHit(item_id, title, 0.0, ()) for item_id, title in cursor.fetchall())


def _documents(filters, candidates, extra_hits, hostname):
    snippets = {
        hit.item_id: [e.snippet for e in hit.evidence]
        for hit in extra_hits
    }
    with connection.cursor() as cursor:
        cursor.execute(
            DOCUMENTS_SQL, {**asdict(filters), "candidate_ids": list(candidates), "hostname": hostname}
        )
        documents = {}
        for item_id, title, description, note, url in cursor.fetchall():
            evidence = candidates[item_id].evidence
            documents[item_id] = {
                "title": title,
                "description": description,
                "note": note,
                "supporting_text": tuple(dict.fromkeys(
                    [*(e.snippet for e in evidence), *snippets.get(item_id, ())]
                )),
                "passage": "\n".join(
                    field for field in (title, description, note, *(e.snippet for e in evidence if e.source != "item"))
                    if field
                )[:reranking.MAX_PASSAGE_CHARS],
                "source_url": url or "",
            }
    return documents


def _prior(hits):
    return {hit.item_id: 1 / sqrt(rank) for rank, hit in enumerate(hits, 1)}


def find_other_sources(service, filters, original_query, detail, limit):
    page = SearchPage(match_kind="other_sources", ranking="local_lexical")
    query = normalize_query(original_query)
    if not any(character.isalnum() for character in query):
        return page
    detail = normalize_query(detail)

    @cache
    def app_hits():
        return service.search(filters, original_query, limit=PRIOR_DEPTH, expand=True, verify_quotes=False).hits

    deep = find_deep_sources(filters, original_query.strip(), detail, limit, app_hits)
    if deep is not None:
        return deep
    app = app_hits()
    extras = detail_hits(filters, detail)
    broad = _broader_hits(filters, query)
    primary_ids = list(dict.fromkeys(
        hit.item_id for hit in (*broad[:BROAD_DEPTH], *app[:APP_DEPTH])
    ))
    candidates = {hit.item_id: hit for hit in (*extras, *broad, *app)}
    if not candidates:
        return page
    if not detail:
        candidates = {item_id: candidates[item_id] for item_id in primary_ids}
    documents = _documents(filters, candidates, extras, source_host(detail))
    ids = [item_id for item_id in primary_ids if item_id in documents]
    passages = [documents[item_id]["passage"] for item_id in ids]
    logits = reranking.score_passages(original_query, passages)
    app_prior, broad_prior = _prior(app), _prior(broad)
    scores = {
        item_id: raw + app_prior.get(item_id, 0) + broad_prior.get(item_id, 0)
        for item_id, raw in zip(ids, logits or (0.0,) * len(ids), strict=True)
    }
    ordered = sorted(ids, key=scores.__getitem__, reverse=True)[:limit]
    if detail and documents:
        available = candidate_order(
            ordered,
            [hit.item_id for hit in app if hit.item_id in documents],
            [hit.item_id for hit in broad if hit.item_id in documents],
            [hit.item_id for hit in extras if hit.item_id in documents],
        )
        ordered = rank_with_detail(detail, ordered, available, documents, limit=limit)
    hits = tuple(replace(candidates[item_id], score=scores.get(item_id, 0.0)) for item_id in ordered)
    return replace(page, hits=hits, ranking="local_bge" if logits is not None else "local_lexical")
