"""G08 offline benchmark helpers; no production rule or database side effects."""
import hashlib
import json
from datetime import datetime
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "g08_independent.json"
KINDS = {"topics": "topic", "tags": "tag", "projects": "project"}


def load_corpus(path=FIXTURE):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = data["items"]
    if data["split"] != "holdout" or not 30 <= len(rows) <= 50:
        raise ValueError("expected 30–50 locked holdout items")
    for key in ("url", "publication", "retrieved", "commit", "license", "license_url"):
        if not data["source"].get(key):
            raise ValueError("missing source provenance: " + key)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate ID")
    if len({r["text"].strip() for r in rows}) != len(rows):
        raise ValueError("duplicate content")
    if any(not r["text"].strip() or not r.get("source_url") for r in rows):
        raise ValueError("empty content or source")
    labels(data)
    if any(r["source_topic"] not in data["taxonomy"]["topics"] or not r["source_article"]
           or r["source_url"] != data["source"]["url"] for r in rows):
        raise ValueError("invalid source anchor or pinned source URL")
    return data


def corpus_hash(corpus):
    canonical = json.dumps(corpus, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def labels(corpus):
    result = set()
    for key, kind in KINDS.items():
        names = corpus["taxonomy"][key]
        if len(set(names)) != len(names) or any(not n.strip() for n in names):
            raise ValueError("duplicate or empty taxonomy name")
        result.update(f"{kind}:{name}" for name in names)
    return result


def blank_review(corpus):
    """Show neutral IDs and text, not provenance article labels or predictions."""
    return {
        "schema": 1,
        "corpus_sha256": corpus_hash(corpus),
        "review_origin": "independent_human",
        "reviewer_id": "",
        "reviewed_at": "",
        "attest_before_results": False,
        "allowed_assignments": sorted(labels(corpus)),
        "source_attribution": {
            key: corpus["source"][key]
            for key in ("name", "authors", "publication", "url", "license", "license_url", "paper")
        },
        "items": [
            {"id": r["id"], "text": r["text"], "assignments": None, "related": None}
            for r in corpus["items"]
        ],
    }


def _index(corpus, payload):
    if payload.get("schema") != 1 or payload.get("corpus_sha256") != corpus_hash(corpus):
        raise ValueError("schema or corpus hash mismatch")
    rows = payload["items"]
    indexed = {r["id"]: r for r in rows}
    if len(rows) != len(indexed) or set(indexed) != {r["id"] for r in corpus["items"]}:
        raise ValueError("missing, duplicate or unknown item ID")
    return indexed


def _list(value, allowed, *, limit=None):
    if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
        raise ValueError("expected explicit list")
    if len(set(value)) != len(value) or set(value) - allowed:
        raise ValueError("duplicate or unknown value")
    if limit is not None and len(value) > limit:
        raise ValueError("too many ranked results")
    return value


def ratio(n, d):
    return {"numerator": n, "denominator": d, "value": n / d if d else None}


def _predictions(corpus, predictions):
    rows = _index(corpus, predictions)
    allowed = labels(corpus)
    ids = set(rows)
    for item_id, row in rows.items():
        _list(row["auto"], allowed)
        _list(row["related_top5"], ids - {item_id}, limit=5)
        if not isinstance(row["classification_status"], str):
            raise ValueError("missing classification status")
    return rows


def _review(corpus, review):
    rows = _index(corpus, review)
    allowed = labels(corpus)
    originals = {r["id"]: r["text"] for r in corpus["items"]}
    if set(_list(review["allowed_assignments"], allowed)) != allowed:
        raise ValueError("review taxonomy changed")
    filled = False
    for item_id, row in rows.items():
        if row.get("text") != originals[item_id]:
            raise ValueError("review text changed")
        for field, options in (("assignments", allowed), ("related", set(rows) - {item_id})):
            if row[field] is not None:
                _list(row[field], options)
                filled = True
    if filled:
        if (review.get("review_origin") != "independent_human"
                or review.get("attest_before_results") is not True
                or not isinstance(review.get("reviewer_id"), str)
                or not review["reviewer_id"].strip()):
            raise ValueError("filled review needs independent reviewer attestation")
        try:
            when = datetime.fromisoformat(review["reviewed_at"])
            if when.utcoffset() is None:
                raise ValueError("review time must include timezone")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("review time must be ISO 8601 with timezone") from exc
    return rows


def source_anchor_report(corpus, predictions):
    """Positive-only article provenance proxy, explicitly NOT semantic gold."""
    predicted = _predictions(corpus, predictions)
    by_id = {r["id"]: r for r in corpus["items"]}
    total = len(by_id)
    labels_found = related_found = expected_peers = related_pairs_found = 0
    per_item = []
    for item_id, row in by_id.items():
        auto = set(predicted[item_id]["auto"])
        ranked = set(predicted[item_id]["related_top5"])
        topic = "topic:" + row["source_topic"]
        peers = {k for k, r in by_id.items()
                 if k != item_id and r["source_article"] == row["source_article"]}
        hits = peers & ranked
        labels_found += topic in auto
        related_found += bool(hits)
        expected_peers += len(peers)
        related_pairs_found += len(hits)
        per_item.append({
            "id": item_id, "source_topic_found": topic in auto,
            "same_article_peer_in_top5": bool(hits),
        })
    return {
        "status": "SOURCE_METADATA_PROXY_ONLY",
        "source_topic_anchor_recall": ratio(labels_found, total),
        "same_article_anchor_hit_at5": ratio(related_found, total),
        "same_article_anchor_recall_at5": ratio(related_pairs_found, expected_peers),
        "auto_assignment_count": sum(len(r["auto"]) for r in predicted.values()),
        "auto_project_count": sum(
            a.startswith("project:") for r in predicted.values() for a in r["auto"]
        ),
        "items_without_auto_assignment": ratio(
            sum(not r["auto"] for r in predicted.values()), total
        ),
        "classification_status_unclassified": ratio(
            sum(r["classification_status"] == "unclassified" for r in predicted.values()), total
        ),
        "related_suggestions_returned_top5": sum(
            len(r["related_top5"]) for r in predicted.values()
        ),
        "per_item": per_item,
        "limitation": "Same-article peers and source topics are positive anchors only. "
                      "No negative labels, semantic precision or human signoff inferred.",
    }


def score(corpus, predictions, review):
    """Score independently judged rows only; null means unreviewed, [] means none."""
    predicted = _predictions(corpus, predictions)
    judged = _review(corpus, review)
    n = len(predicted)
    audited = correct = expected = eligible = covered = correct_covered = 0
    reviewed = wrong_projects = project_count = corrections = edits = 0
    related_reviewed = related_returned = related_correct = related_expected = 0
    positive_queries = hit_queries = 0
    details = []
    for item_id, row in judged.items():
        result = predicted[item_id]
        detail = {"id": item_id}
        if row["assignments"] is not None:
            reviewed += 1
            truth, auto = set(row["assignments"]), set(result["auto"])
            matched, missing, extra = auto & truth, truth - auto, auto - truth
            audited += len(auto)
            correct += len(matched)
            expected += len(truth)
            eligible += bool(truth)
            covered += bool(truth and auto)
            correct_covered += bool(matched)
            project_count += sum(a.startswith("project:") for a in auto)
            wrong_projects += sum(a.startswith("project:") for a in extra)
            corrections += bool(missing or extra)
            edits += len(missing) + len(extra)
            detail.update(missing=sorted(missing), extra=sorted(extra))
        if row["related"] is not None:
            related_reviewed += 1
            truth = set(row["related"])
            ranked = result["related_top5"]
            hits = truth & set(ranked)
            related_returned += len(ranked)
            related_correct += len(hits)
            related_expected += len(truth)
            positive_queries += bool(truth)
            hit_queries += bool(hits)
            detail.update(related_hits=sorted(hits),
                          related_wrong_top5=[p for p in ranked if p not in truth])
        details.append(detail)

    def status(count):
        return "COMPLETE_REVIEW" if count == n else "PARTIAL_REVIEW" if count else "NOT_RUN"

    return {
        "status": ("COMPLETE_REVIEW" if reviewed == related_reviewed == n
                   else "PARTIAL_REVIEW" if reviewed or related_reviewed else "NOT_RUN"),
        "assignment_review_status": status(reviewed),
        "related_review_status": status(related_reviewed),
        "reviewer_attestation": review.get("attest_before_results") is True,
        "assignment_reviewed_items": ratio(reviewed, n),
        "related_reviewed_items": ratio(related_reviewed, n),
        "assignment_precision": ratio(correct, audited),
        "false_assignment_rate": ratio(audited - correct, audited),
        "assignment_recall": ratio(correct, expected),
        "eligible_item_coverage": ratio(covered, eligible),
        "correct_eligible_item_coverage": ratio(correct_covered, eligible),
        "false_project_assignments": ratio(wrong_projects, project_count),
        "items_requiring_correction": ratio(corrections, reviewed),
        "minimum_label_edit_operations": edits if reviewed else None,
        "label_edits_per_reviewed_item": ratio(edits, reviewed),
        "items_without_auto_assignment": ratio(
            sum(not r["auto"] for r in predicted.values()), n
        ),
        "classification_status_unclassified": ratio(
            sum(r["classification_status"] == "unclassified" for r in predicted.values()), n
        ),
        "related_precision_at5": ratio(related_correct, related_returned),
        "related_recall_at5": ratio(related_correct, related_expected),
        "related_hit_rate_at5": ratio(hit_queries, positive_queries),
        "per_item": details,
    }
