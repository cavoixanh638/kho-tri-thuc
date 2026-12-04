"""Replay an explicit follow-up that competes for the last universal-fusion slot."""

import argparse
from collections import Counter, defaultdict
from math import ceil, sqrt
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from encode_pool import ROOT, keyed, read, sha
from passage_index import PassageIndex
from replay import load_benchmark, reranked, write


RANK_DEPTH = 25
PAGE_SIZE = 5
REPLACEMENT_MARGIN = 1.0
MIN_APPEND_LOGIT = -2.0


def rank_priors(signals):
    priors = defaultdict(float)
    for system in ("app", "qlvb"):
        for rank, doc in enumerate(signals[system][:RANK_DEPTH], 1):
            priors[doc] += 1 / sqrt(rank)
    return priors


def follow_up(index, query, signals, baseline, passages, model):
    """Use query and retrieval signals only, after the user requests more results."""
    start = perf_counter()
    pool = set(signals["ids"])
    retrieved = set(signals["app"][:RANK_DEPTH] + signals["qlvb"][:RANK_DEPTH])
    matches = index.search(query)
    local = next((doc for doc in matches if doc in retrieved and doc not in pool), None)
    independent = next((doc for doc in matches if doc not in pool and doc != local), None)
    nominated = [(route, doc) for route, doc in (("top25_union", local), ("whole_corpus", independent)) if doc]
    priors = rank_priors(signals)
    previous = None
    if len(baseline) == PAGE_SIZE:
        last = baseline[-1]
        previous = {"doc": last, "score": signals["logits"][signals["ids"].index(last)] + priors[last]}
    lookup_ms = (perf_counter() - start) * 1000

    start = perf_counter()
    logits = model.scores(query, [passages[doc] for _, doc in nominated]) if nominated else ()
    model_ms = (perf_counter() - start) * 1000 if nominated else 0.0
    choices = []
    for (route, doc), raw in zip(nominated, logits, strict=True):
        logit = round(raw, 6)
        choices.append({"doc": doc, "route": route, "bm25": matches[doc].score,
                        "coverage": matches[doc].coverage, "logit": logit,
                        "prior": priors[doc], "score": logit + priors[doc]})

    eligible = [choice for choice in choices if (
        choice["score"] >= previous["score"] + REPLACEMENT_MARGIN if previous
        else choice["logit"] >= MIN_APPEND_LOGIT
    )]
    selected = max(eligible, key=lambda choice: choice["score"], default=None)
    page = baseline[:PAGE_SIZE - 1] + [selected["doc"]] if selected else baseline
    return {"baseline": baseline, "previous_last": previous, "choices": choices,
            "selected": selected["doc"] if selected else None, "page": page,
            "lookup_ms": round(lookup_ms, 3), "model_ms": round(model_ms, 3)}


def evaluate(cases, rows):
    total = Counter()
    by_dataset = defaultdict(Counter)
    for case, row in zip(cases, rows, strict=True):
        gold = set(case["accept"])
        before = bool(gold.intersection(row["baseline"]))
        after = bool(gold.intersection(row["page"]))
        dataset = case["dataset"]
        for counts in (total, by_dataset[dataset]):
            counts.update({"questions": 1, "supported": bool(gold), "missing": not gold,
                           "baseline_hit5": before, "hit5": after,
                           "gained": after and not before, "lost": before and not after,
                           "changed": bool(row["selected"]), "changed_missing": not gold and bool(row["selected"]),
                           "candidate_pairs": len(row["choices"])})
    return {"total": dict(total), "by_dataset": {key: dict(value) for key, value in sorted(by_dataset.items())}}


def latency(samples):
    values = sorted(samples)
    if not values:
        return {"n": 0, "median": None, "p95": None}
    return {"n": len(values), "median": round(median(values), 3), "p95": values[ceil(0.95 * len(values)) - 1]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "signals", "rows", "model-dir", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    corpus, _, inputs = load_benchmark(args.corpus, args.signals)
    receipt = read(args.rows)
    corpus_sha = sha(args.corpus)
    signals_sha = sha(args.signals)
    if (receipt["version"] != corpus["version"] or receipt["corpus_sha256"] != corpus_sha
            or receipt["signals_sha256"] != signals_sha):
        raise ValueError("Universal-fusion rows do not match the corpus and signals")
    previous = keyed(receipt["rows"])
    if previous.keys() != {case["id"] for case, _ in inputs}:
        raise ValueError("Universal-fusion rows do not cover this benchmark")
    for case, signals in inputs:
        if previous[case["id"]]["universal"] != reranked(signals, 1, 1):
            raise ValueError(f"Universal page does not match fusion scores for {case['id']}")

    sys.path.insert(0, str(ROOT / "apps/backend"))
    from search import prepare_bge, reranking

    if not all(prepare_bge.matches_pin(args.model_dir / name, size, digest)
               for name, (size, digest) in prepare_bge.MODEL_FILES.items()):
        raise ValueError("Missing or modified BGE model files")
    start = perf_counter()
    index = PassageIndex(corpus["items"])
    passages = {item["id"]: "\n".join(item[field] for field in ("title", "description", "note") if item.get(field))
                [:reranking.MAX_PASSAGE_CHARS] for item in corpus["items"]}
    build_ms = (perf_counter() - start) * 1000
    model = reranking._BgeReranker(args.model_dir)
    model.scores("tìm tài liệu", ["tài liệu đã chọn"])

    rows = []
    for count, (case, signals) in enumerate(inputs, 1):
        key = case["id"]
        row = follow_up(index, case["query"].strip(), signals, previous[key]["universal"], passages, model)
        rows.append({"id": key, **row})
        if count % 50 == 0 or count == len(inputs):
            print(f"Scored {count}/{len(inputs)} follow-up requests", flush=True)

    summary = evaluate([case for case, _ in inputs], rows)
    times = {"index_build": round(build_ms, 3), "lookup": latency([row["lookup_ms"] for row in rows]),
             "model": latency([row["model_ms"] for row in rows if row["choices"]]),
             "follow_up": latency([row["lookup_ms"] + row["model_ms"] for row in rows])}
    write(args.out, {"version": corpus["version"], "corpus_sha256": corpus_sha, "signals_sha256": signals_sha,
                     "rows_sha256": sha(args.rows), "runner_sha256": sha(Path(__file__)),
                     "index_sha256": sha(Path(__file__).with_name("passage_index.py")),
                     "model_revision": prepare_bge.MODEL_REVISION,
                     "settings": {"rank_depth": RANK_DEPTH, "page_size": PAGE_SIZE,
                                  "replacement_margin": REPLACEMENT_MARGIN, "min_append_logit": MIN_APPEND_LOGIT},
                     "summary": summary, "times_ms": times, "rows": rows})
    print(summary["total"], flush=True)


if __name__ == "__main__":
    main()
