"""Build the explicit five-source page from notes the requester can open now."""

from dataclasses import asdict
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.db import connection

from . import deep_encoder, deep_qlvb, reranking
from .deep_lexical import DeepDocument
from .deep_ranking import rank_deep_context
from .deep_start_profile import count, stage, timed
from .detail_ranking import candidate_order, rank_with_detail, source_host
from .queries import VISIBLE_ITEMS
from .services import SearchEvidence, SearchHit, SearchPage


_ITEMS = f"""
WITH {VISIBLE_ITEMS}
SELECT i.id, i.title, i.note, i.description,
       COALESCE((SELECT left(min(s.canonical_url), 4096) FROM catalog_source s
                 WHERE s.item_id = i.id HAVING count(DISTINCT s.canonical_url) = 1), '')
FROM visible_items i ORDER BY i.id
"""


@timed("deep_total")
def find_deep_sources(filters, query, detail, limit, app_hits):
    directory = settings.SEARCH_DEEP_MODEL_DIR
    if not directory or not settings.SEARCH_BGE_MODEL_DIR or not (Path(directory) / "model.onnx").is_file():
        return None
    with stage("scope_read"):
        with connection.cursor() as cursor:
            cursor.execute(_ITEMS, asdict(filters))
            documents = tuple(DeepDocument(str(uid), title, note, description, url)
                              for uid, title, note, description, url in cursor.fetchall())
    count("visible_documents", len(documents))
    if not documents:
        return SearchPage(match_kind="other_sources", ranking="deep_context")
    signals = deep_encoder.semantic_features(query, documents, model_dir=directory, cache_dir=settings.SEARCH_DEEP_CACHE_DIR)
    if signals is None:
        return None
    app_order = tuple(str(hit.item_id) for hit in app_hits)
    with stage("qlvb_retrieval"):
        wide_order = deep_qlvb.retrieval_order(query, filters, signals)
    ranked = rank_deep_context(query, documents, app_order=app_order, qlvb_order=wide_order,
                               dense_scores=signals.dense_scores, token_ranker=signals.token_ranker,
                               score_pairs=reranking.score_passages)
    if ranked is None:
        return None

    order = [UUID(key) for key in ranked.page]
    with stage("detail_ranking"):
        if detail:
            # An independently retrieved detail may bring in a note outside both original pools.
            from .related_sources import _documents, detail_hits

            by_id = {UUID(doc.id): doc for doc in documents}
            known = {hit.item_id: hit for hit in app_hits}
            extras = detail_hits(filters, detail)
            candidates = candidate_order(order, list(known), [UUID(key) for key in wide_order],
                                         [hit.item_id for hit in extras])
            known.update((hit.item_id, hit) for hit in extras if hit.item_id not in known)
            candidates = [uid for uid in candidates if uid in by_id]
            hits = {uid: known.get(uid) or SearchHit(uid, by_id[uid].title, 0.0, ()) for uid in candidates}
            fields = _documents(filters, hits, extras, source_host(detail))
            order = rank_with_detail(detail, order, candidates, fields, limit=limit)

    # A long first-time index build may overlap deletion or a group change. Check the
    # visible rows again and render the current text, even if an item changed during ranking.
    with stage("visibility_recheck"):
        with connection.cursor() as cursor:
            cursor.execute(f"""WITH {VISIBLE_ITEMS} SELECT id, title, description, note
                                FROM visible_items WHERE id = ANY(%(ids)s::uuid[])""", {**asdict(filters), "ids": order})
            visible = {uid: (title, description, note) for uid, title, description, note in cursor.fetchall()}
    hits = []
    for uid in order:
        if uid not in visible:
            continue
        title, description, note = visible[uid]
        excerpt = ranked.excerpts.get(str(uid))
        if excerpt and any(excerpt in field for field in (note, description, title)):
            snippet = excerpt
        else:
            snippet = (note or description or title)[:320]
        evidence = (SearchEvidence("item", snippet, None, {}),) if snippet else ()
        hits.append(SearchHit(uid, title, 1.0 / (len(hits) + 1), evidence))
        if len(hits) == limit:
            break
    return SearchPage(hits=tuple(hits), match_kind="other_sources", ranking="deep_context")
