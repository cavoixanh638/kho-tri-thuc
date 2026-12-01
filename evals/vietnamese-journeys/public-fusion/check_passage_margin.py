"""Compare confidence margins on the development bank, grouping questions by source note."""

import argparse
from collections import Counter
import hashlib
from pathlib import Path

from encode_pool import keyed, read, sha
from passage_rescue import winner
from replay import DEV_VERSION, RELEASES, write


BASE = (-2, None)
RULES = [(cutoff, margin) for cutoff in (-4, -3, -2, -1, 0) for margin in (0.5, 1, 2, 3)]
DEV_SCORES = "adc5ced26671c2e1eccd080b4c4b5c90d5a7d22d1ee39632a18a33006d0263ec"


def predict(row, rule):
    first = winner(row)
    cutoff, margin = rule
    if not first or first["coverage"] < 0.25 or first["logit"] < cutoff:
        return None
    if margin is not None:
        rivals = [c["logit"] for c in row["choices"] if c["doc"] != first["doc"]]
        if not rivals or first["logit"] - max(rivals) < margin:
            return None
    return first["doc"]


def measure(keys, cases, rows, rule):
    counts = Counter(correct=0, wrong_with_source=0, missing_shown=0)
    for key in keys:
        selected = predict(rows[key], rule)
        if selected is None:
            continue
        accepted = cases[key]["accept"]
        if not accepted:
            counts["missing_shown"] += 1
        elif selected in accepted:
            counts["correct"] += 1
        else:
            counts["wrong_with_source"] += 1
    return counts


def quality(counts):
    return counts["correct"], -(counts["wrong_with_source"] + counts["missing_shown"])


def preserves(trial, base):
    return (trial["correct"] >= base["correct"] and trial["wrong_with_source"] <= base["wrong_with_source"]
            and trial["missing_shown"] <= base["missing_shown"])


def select_rule(train, cases, rows):
    base = measure(train, cases, rows, BASE)
    best_rule, best_counts = BASE, base
    for rule in RULES:
        counts = measure(train, cases, rows, rule)
        if preserves(counts, base) and quality(counts) > quality(best_counts):
            best_rule, best_counts = rule, counts
    return best_rule


def main(args):
    if sha(args.corpus) != RELEASES[DEV_VERSION] or sha(args.scores) != DEV_SCORES:
        raise ValueError("Expected the published 604 development questions and passage scores")
    cases = keyed(read(args.corpus)["cases"])
    rows = keyed(read(args.scores)["cases"])
    groups = {key: int(hashlib.sha256(cases[key]["reference_doc"].encode()).hexdigest(), 16) % 5 for key in rows}
    base = measure(rows, cases, rows, BASE)
    out_of_fold = Counter()
    folds = []
    for fold in range(5):
        train = [key for key in rows if groups[key] != fold]
        test = [key for key in rows if groups[key] == fold]
        chosen = select_rule(train, cases, rows)
        counts = measure(test, cases, rows, chosen)
        out_of_fold.update(counts)
        folds.append({"fold": fold, "eligible": len(test), "rule": chosen, "results": counts})
    full_rule = select_rule(rows, cases, rows)
    write(args.out, {"corpus_sha256": RELEASES[DEV_VERSION], "scores_sha256": DEV_SCORES,
                     "eligible": len(rows), "supported": sum(bool(cases[k]["accept"]) for k in rows),
                     "source_groups": len({cases[k]["reference_doc"] for k in rows}), "baseline": base,
                     "folds": folds, "out_of_fold": out_of_fold, "full_development_rule": full_rule,
                     "promoted": (full_rule != BASE and preserves(out_of_fold, base)
                                  and quality(out_of_fold) > quality(base))})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "scores", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    main(parser.parse_args())
