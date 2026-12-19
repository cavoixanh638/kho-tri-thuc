"""Offline TF-IDF related-item experiment. Ranking API accepts only id and text."""
import argparse
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path


FIXTURE = Path(__file__).resolve().parents[3] / "apps/backend/catalog/fixtures/g08_independent.json"
SELECTION = Path(__file__).resolve().parents[2] / "vietnamese-journeys/public-web/selection.json"
TOP_K = 5


def terms(text):
    folded = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    words = re.findall(r"[^\W_]+", folded, re.UNICODE)
    return Counter(words + [a + "\u241f" + b for a, b in zip(words, words[1:])])


def rank_related(items):
    """Return top five positive cosine matches, using only each row's id and text."""
    if any(set(row) != {"id", "text"} for row in items):
        raise ValueError("rank input must contain only id and text")
    ids = [row["id"] for row in items]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate item id")
    docs = {row["id"]: terms(row["text"]) for row in items}
    n = len(items)
    df = Counter(term for doc in docs.values() for term in doc)
    idf = {term: math.log((1 + n) / (1 + count)) + 1 for term, count in df.items()}
    vectors = {key: {t: count * idf[t] for t, count in doc.items()} for key, doc in docs.items()}
    norms = {key: math.sqrt(sum(v * v for v in vector.values()))
             for key, vector in vectors.items()}
    output = {}
    for item_id in ids:
        scored = []
        for other_id in ids:
            if other_id == item_id:
                continue
            left, right = vectors[item_id], vectors[other_id]
            common = left.keys() & right.keys()
            if not common or not norms[item_id] or not norms[other_id]:
                continue
            cosine = math.fsum(left[t] * right[t] for t in common) / (norms[item_id] * norms[other_id])
            if cosine > 0:
                scored.append((cosine, other_id))
        scored.sort(key=lambda pair: (-pair[0], pair[1]))
        output[item_id] = [other for _, other in scored[:TOP_K]]
    return output


def evaluate(ranked, source_article):
    """Use source_article only after ranking, as a positive-only provenance anchor."""
    n = len(source_article)
    if set(ranked) != set(source_article):
        raise ValueError("Source mapping does not match the ranked sample")
    for key, peers in ranked.items():
        if key in peers or len(peers) != len(set(peers)) or set(peers) - set(source_article):
            raise ValueError("Invalid peer identity")
    sizes = Counter(source_article.values())
    results = {"queries": n, "random_opportunity": {}}
    for k in (1, 3, 5):
        hits = sum(any(source_article.get(peer) == source_article[item]
                       for peer in ranked.get(item, [])[:k]) for item in source_article)
        results[f"same_article_hit_at{k}"] = {"hits": hits, "queries": n, "rate": hits / n if n else None}
        # Random ordering without replacement. Articles may have zero or many peers.
        if n > 1:
            drawn = min(k, n - 1)
            misses = sum(size * math.comb(n - size, drawn) for size in sizes.values())
            results["random_opportunity"][str(k)] = 1 - misses / (n * math.comb(n - 1, drawn))
        else:
            results["random_opportunity"][str(k)] = None
    results["returned_queries"] = sum(bool(peers) for peers in ranked.values())
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path,
                        help="Pinned XQuAD JSON input; source blob is verified before use")
    args = parser.parse_args()
    corpus = json.loads(FIXTURE.read_text(encoding="utf-8"))
    if args.input is None:
        ranked = rank_related([{"id": row["id"], "text": row["text"]} for row in corpus["items"]])
        source_article = {row["id"]: row["source_article"] for row in corpus["items"]}
        print(json.dumps(evaluate(ranked, source_article), ensure_ascii=False, indent=2))
        return
    raw = args.input.read_bytes()
    expected_blob = corpus["source"]["blob"]
    actual_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if actual_blob != expected_blob:
        raise SystemExit(f"XQuAD Git blob mismatch: {actual_blob} != {expected_blob}")
    source = json.loads(raw.decode("utf-8-sig"))
    excluded = {row["source_article"] for row in corpus["items"]}
    rows, article_by_id = [], {}
    sampled_questions = set()
    sampled_paragraphs = []
    for article in source["data"]:
        title = article["title"]
        if title in excluded:
            continue
        paragraphs = article["paragraphs"]
        if len(paragraphs) < 2:
            continue
        for paragraph in paragraphs[:2]:
            item_id = hashlib.sha256(paragraph["context"].encode("utf-8")).hexdigest()
            questions = {"xquad-" + qa["id"] for qa in paragraph["qas"]}
            sampled_questions.update(questions)
            sampled_paragraphs.append(questions)
            rows.append({"id": item_id, "text": paragraph["context"]})
            article_by_id[item_id] = title
    if not rows:
        raise SystemExit("No eligible two-paragraph articles in input")
    selected_ids = {row["id"] for row in json.loads(SELECTION.read_text(encoding="utf-8"))
                    if row["id"].startswith("xquad-")}
    selected_articles = {
        article["title"] for article in source["data"]
        if any("xquad-" + qa["id"] in selected_ids
               for paragraph in article["paragraphs"] for qa in paragraph["qas"])
    }
    sampled_articles = set(article_by_id.values())
    ranked = rank_related(rows)
    report = evaluate(ranked, article_by_id)
    report.update(
        verified_git_blob=actual_blob,
        excluded_articles_in_fixture=len(excluded),
        eligible_articles=len(sampled_articles),
        public_web_selected_xquad_ids=len(selected_ids),
        sampled_question_overlap=len(selected_ids & sampled_questions),
        sampled_paragraphs_with_selected_question=sum(bool(group & selected_ids) for group in sampled_paragraphs),
        sampled_articles_with_selected_question=len(sampled_articles & selected_articles),
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
