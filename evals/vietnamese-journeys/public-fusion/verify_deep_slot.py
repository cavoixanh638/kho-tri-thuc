"""Reconstruct the two nominations and the published fifth-place decision from saved logits."""

import argparse
from collections import Counter, defaultdict
from math import isclose, isfinite, sqrt
from pathlib import Path

import numpy as np

from encode_pool import keyed, read, sha
from passage_index import PassageIndex
from passage_rescue import metrics, timings
from replay import HERE, load_benchmark, reranked, write


def paired_intervals(clusters):
    values = np.array([clusters[k] for k in sorted(clusters)], dtype=np.int64)
    rng = np.random.Generator(np.random.PCG64(20261201))
    samples = []
    for _ in range(100):
        chosen = rng.integers(len(values), size=(100, len(values)))
        totals = values[chosen].sum(axis=1)
        samples.append(100 * totals[:, 1:] / totals[:, :1])
    bounds = np.percentile(np.concatenate(samples), [2.5, 97.5], axis=0)
    return {"reference_groups": len(values), "replicates": 10000, "seed": 20261201,
            "vs_universal_pp": bounds[:, 0].round(4).tolist(), "vs_previous_pp": bounds[:, 1].round(4).tolist()}


def verify(path, corpus_path, signals_path, old_path):
    corpus, _, cases = load_benchmark(corpus_path, signals_path)
    receipt = read(path)
    if (receipt["runner_sha256"] != sha(HERE / "deep_slot.py") or receipt["index_sha256"] != sha(HERE / "passage_index.py")
            or receipt["corpus_sha256"] != sha(corpus_path) or receipt["signals_sha256"] != sha(signals_path)
            or receipt["rows_sha256"] != sha(old_path)
            or receipt["settings"] != {"rank_depth": 25, "page_size": 5, "replacement_margin": 1.0, "min_append_logit": -2.0}):
        raise ValueError("The receipt does not match the frozen rule or inputs")
    index = PassageIndex(corpus["items"])
    rows = keyed(receipt["rows"])
    original = keyed(read(old_path)["rows"])
    if original.keys() != rows.keys() or rows.keys() != {case["id"] for case, _ in cases}:
        raise ValueError("Mismatched question IDs")
    counts = Counter()
    paired = {"gained": [], "lost": []}
    gains_by_route = Counter()
    missed = Counter()
    versus_previous = Counter(gained=0, lost=0)
    clusters = defaultdict(lambda: [0, 0, 0])
    grouped = defaultdict(Counter)
    for case, signal in cases:
        key = case["id"]
        row = rows[key]
        old = reranked(signal, 1, 1)
        if row["baseline"] != old or original[key]["universal"] != old:
            raise ValueError(f"Different baseline for {key}")
        priors = defaultdict(float)
        for system in (signal["app"], signal["qlvb"]):
            for rank, doc in enumerate(system[:25], 1):
                priors[doc] += 1 / sqrt(rank)
        matches = index.search(case["query"].strip())
        outsiders = [doc for doc in matches if doc not in signal["ids"]]
        local = next((doc for doc in outsiders if doc in priors), None)
        global_doc = next((doc for doc in outsiders if doc != local), None)
        nominees = [(route, doc) for route, doc in (("top25_union", local), ("whole_corpus", global_doc)) if doc]
        if [(entry["route"], entry["doc"]) for entry in row["choices"]] != nominees:
            raise ValueError(f"Different lexical nominations for {key}")
        incumbent = None
        if len(old) == 5:
            incumbent = signal["logits"][signal["ids"].index(old[4])] + priors[old[4]]
        expected_last = {"doc": old[4], "score": incumbent} if incumbent is not None else None
        if row["previous_last"] != expected_last:
            raise ValueError(f"Different fifth-place score for {key}")
        eligible = []
        for entry in row["choices"]:
            doc = entry["doc"]
            score = entry["logit"] + priors[doc]
            if (not isfinite(score) or not isclose(score, entry["score"]) or not isclose(priors[doc], entry["prior"])
                    or entry["bm25"] != matches[doc].score or entry["coverage"] != matches[doc].coverage):
                raise ValueError(f"Different retrieval signals for {key}")
            qualifies = score >= incumbent + 1 if incumbent is not None else entry["logit"] >= -2
            if qualifies:
                eligible.append((score, doc))
        chosen = max(eligible, key=lambda pair: pair[0])[1] if eligible else None
        new = old[:4] + [chosen] if chosen else old
        if row["selected"] != chosen or row["page"] != new:
            raise ValueError(f"Different displayed results for {key}")
        before, after = metrics(case, old), metrics(case, new)
        accepted = set(case["accept"])
        previous_hit = bool(accepted.intersection(original[key]["previous"]))
        versus_previous.update(gained=int(after["hit5"] > previous_hit), lost=int(after["hit5"] < previous_hit))
        if accepted:
            group = clusters[case["reference_doc"]]
            group[0] += 1
            group[1] += after["hit5"] - before["hit5"]
            group[2] += after["hit5"] - previous_hit
        if before["hit5"] != after["hit5"]:
            paired["gained" if after["hit5"] else "lost"].append(key)
            if after["hit5"]:
                gains_by_route[next(route for route, doc in nominees if doc == chosen)] += 1
        if accepted and not after["hit5"]:
            if accepted.intersection(signal["ids"]):
                missed["inside_original_pool"] += 1
            elif any(doc in accepted for _, doc in nominees):
                missed["nominated_but_did_not_make_page"] += 1
            elif accepted.intersection(priors):
                missed["in_top25_but_not_nominated"] += 1
            else:
                missed["outside_both_top25_and_not_nominated"] += 1
        for bucket in (counts, grouped["dataset/" + case["dataset"]], grouped["kind/" + case["kind"]]):
            bucket.update(after)
            bucket.update(baseline_hit5=before["hit5"], changed=int(new != old), pairs=len(nominees),
                          changed_missing=int(new != old and not case["accept"]),
                          gained=int(after["hit5"] > before["hit5"]), lost=int(after["hit5"] < before["hit5"]))
    tally = receipt["summary"]["total"]
    for name in ("supported", "missing", "baseline_hit5", "hit5", "gained", "lost", "changed", "changed_missing"):
        if counts[name] != tally[name]:
            raise ValueError(f"Mismatched published total for {name}")
    if counts["pairs"] != tally["candidate_pairs"]:
        raise ValueError("Mismatched number of scored candidates")
    latency = timings([round(r["lookup_ms"] + r["model_ms"], 3) for r in rows.values()])
    return {"corpus_sha256": sha(corpus_path), "deep_receipt_sha256": sha(path), "counts": counts,
            "paired_question_ids": paired, "versus_previous": versus_previous,
            "gained_by_nomination": gains_by_route, "remaining_supported_misses": missed,
            "groups": grouped, "paired_bootstrap_95": paired_intervals(clusters), "additional_time_ms": latency}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("deep", "corpus", "signals", "rows", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    write(args.out, verify(args.deep, args.corpus, args.signals, args.rows))
