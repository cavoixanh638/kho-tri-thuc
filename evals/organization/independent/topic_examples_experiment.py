"""Offline thought experiment: suggest source topics using labeled examples."""
import argparse
import hashlib
import json
from pathlib import Path

from tfidf_experiment import FIXTURE, rank_related


def score_queries(examples, queries, *, omit_correct_example=False):
    """Score one query at a time so its rank never depends on other queries."""
    if len({row["article"] for row in examples}) != len(examples):
        raise ValueError("One example per group required")
    hits = {1: 0, 3: 0}
    returned = 0
    for query in queries:
        library = [row for row in examples
                   if not (omit_correct_example and row["article"] == query["article"])]
        groups = {row["id"]: row["article"] for row in library}
        rows = [{"id": row["id"], "text": row["text"]} for row in [*library, query]]
        ranked = rank_related(rows)[query["id"]]
        returned += bool(ranked)
        for k in hits:
            hits[k] += any(groups[key] == query["article"] for key in ranked[:k])
    n = len(queries)
    result = {"queries": n, "returned": returned}
    if omit_correct_example:
        result["wrong_group_suggestions"] = returned
    else:
        for k, count in hits.items():
            result[f"correct_group_hit_at{k}"] = {
                "hits": count, "queries": n, "rate": count / n if n else None,
            }
    return result


def prepare(fixture, raw_path):
    raw_bytes = raw_path.read_bytes()
    expected = fixture["source"]["blob"]
    actual = hashlib.sha1(b"blob " + str(len(raw_bytes)).encode() + b"\0" + raw_bytes).hexdigest()
    if actual != expected:
        raise ValueError(f"XQuAD blob mismatch {actual} != {expected}")
    raw = json.loads(raw_bytes.decode("utf-8-sig"))
    grouped = {}
    for row in fixture["items"]:
        grouped.setdefault(row["source_article"], []).append(row)
    if len(grouped) != 20 or any(len(items) != 2 for items in grouped.values()):
        raise ValueError("Expected exactly 20 fixture articles with two paragraphs each")
    for pair in grouped.values():
        pair.sort(key=lambda row: row["paragraph_index"])
    example40 = [{"id": rows[0]["id"], "text": rows[0]["text"], "article": article}
                 for article, rows in grouped.items()]
    query40 = [{"id": rows[1]["id"], "text": rows[1]["text"], "article": article}
               for article, rows in grouped.items()]

    def example(paragraph, title):
        body = paragraph["context"]
        return {"id": hashlib.sha256(body.encode("utf-8")).hexdigest(), "text": body, "article": title}

    extra_examples, extra_queries = [], []
    for article in raw["data"]:
        key = article["title"]
        paragraphs = article["paragraphs"]
        if key in grouped or len(paragraphs) < 5:
            continue
        extra_examples.append(example(paragraphs[0], key))
        # Only the first two paragraphs were seen by the previous pair experiment.
        extra_queries.extend(example(p, key) for p in paragraphs[-3:])
    if len(extra_examples) != 28 or len(extra_queries) != 84:
        raise ValueError("Expected 28 eligible articles and 84 queries")
    if len({r["text"] for r in example40 + query40 + extra_examples + extra_queries}) != 152:
        raise ValueError("Training and query passages must be distinct")
    return actual, example40, query40, extra_examples, extra_queries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="XQuAD JSON matching the fixture blob")
    args = parser.parse_args()
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    blob, examples40, queries40, examples_extra, queries_extra = prepare(fixture, args.input)
    report = {
        "verified_git_blob": blob,
        "fixture_simulation": {
            "example_items": len(examples40), "query_items": len(queries40),
            "example_group_count": len({x["article"] for x in examples40}),
            "with_all_examples": score_queries(examples40, queries40),
            "without_correct_example": score_queries(examples40, queries40, omit_correct_example=True),
        },
        "additional_xquad": {
            "example_items": len(examples_extra), "query_items": len(queries_extra),
            "example_group_count": len({x["article"] for x in examples_extra}),
            "with_all_examples": score_queries(examples_extra, queries_extra),
            "without_correct_example": score_queries(examples_extra, queries_extra, omit_correct_example=True),
        },
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
