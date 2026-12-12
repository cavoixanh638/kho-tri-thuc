"""Count what a single confidence threshold could achieve on an already scored bank."""

import argparse
from itertools import groupby
from pathlib import Path

from replay import code_pins, confidence, features, hits, load_benchmark, read, reranked, sha, write


def measure(cases, policy):
    scored = []
    default_missing_shown = 0
    qlvb_hit5 = 0
    for case, signals in cases:
        default_missing_shown += int(not case["accept"] and bool(signals["default"]))
        qlvb_hit5 += hits(case, signals["qlvb"][:5])[2]
        page = reranked(signals, policy["app_weight"], policy["qlvb_weight"])
        if page:
            score = float(confidence(features(signals, page), policy["gate_model"]))
            scored.append((score, not case["accept"], hits(case, page)))

    total = dict(hit1=0, hit3=0, hit5=0, missing_shown=0)
    best_under_budget = total.copy()
    min_missing_at_native = 0 if qlvb_hit5 == 0 else None
    scored.sort(key=lambda row: row[0], reverse=True)
    for _, same_score in groupby(scored, key=lambda row: row[0]):
        for _, missing, (h1, h3, h5) in same_score:
            total["hit1"] += h1
            total["hit3"] += h3
            total["hit5"] += h5
            total["missing_shown"] += int(missing)
        # Lowering the cutoff can only add visible pages. Candidates within a page stay in order.
        if total["missing_shown"] <= default_missing_shown:
            best_under_budget = total.copy()
        if min_missing_at_native is None and total["hit5"] >= qlvb_hit5:
            min_missing_at_native = total["missing_shown"]
    return {"default_missing_shown_budget": default_missing_shown, "qlvb_hit5_target": qlvb_hit5,
            "best_hits_under_budget": best_under_budget, "min_missing_shown_at_qlvb_hit5": min_missing_at_native}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("corpus", "signals", "config", "out"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    policy = read(args.config)
    if sha(args.config) != args.config.with_suffix(".sha256").read_text().strip() or policy["code_sha256"] != code_pins():
        raise ValueError("Unexpected calibration policy")
    corpus, signals, cases = load_benchmark(args.corpus, args.signals)
    write(args.out, {"version": corpus["version"], "corpus_sha256": signals["corpus_sha256"],
                     "policy_sha256": sha(args.config), **measure(cases, policy)})


if __name__ == "__main__":
    main()
