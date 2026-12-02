"""Choose when to show one source, consult the recorded second search or abstain."""

import argparse
import hashlib
from itertools import chain
from pathlib import Path

import numpy as np

from encode_pool import keyed, read, sha
from passage_scores import implementation
from replay import DEV_VERSION, HERE, confidence, features, fit_logistic, hits, load_benchmark, reranked, write_policy
from wide_search import WEIGHTS, fast_features, rank


MIN_PRECISION_ONE = 0.98
MISSING_BUDGET = 0.20
HEADS = ("one", "fast_five", "verified_five")
FILES = ("wide_search.py", "wide_policy.py", "replay.py", "passage_index.py", "terms.py")


def bank(corpus_path, signals_path, wide_path):
    corpus, _, pairs = load_benchmark(corpus_path, signals_path)
    wide = read(wide_path)
    rows = keyed(wide["rows"])
    if (wide["corpus_sha256"] != sha(corpus_path) or wide["version"] != corpus["version"] or
            rows.keys() != {case["id"] for case, _ in pairs} or
            sha(signals_path) != read(HERE / f"summary-{len(rows)}.json")["signals_sha256"]):
        raise ValueError("Expected complete receipts for the same questions")
    return corpus, [(case, rows[case["id"]], signal) for case, signal in pairs]


def verified_features(row, signal, fast_page, omit=()):
    if omit:
        keep = [i for i, key in enumerate(signal["ids"]) if key not in omit]
        signal = {**signal, **{k: [signal[k][i] for i in keep] for k in ("ids", "logits", "text_cover")},
                  **{k: [key for key in signal[k] if key not in omit] for k in ("app", "qlvb")}}
    page = reranked(signal, 1, 1)
    evidence = features(signal, page) + fast_features(row, page, omit)
    return page, evidence + [int(bool(page) and fast_page[:1] == page[:1])]


def probability(model, evidence):
    return float(confidence(evidence, model))


def fast_decision(row, policy):
    page = rank(row, policy["weights"])
    p = probability(policy["models"]["one"], fast_features(row, page))
    return page, bool(page and p >= policy["cutoffs"]["one"]), p


def select(row, signal, policy):
    fast, shortcut, _ = fast_decision(row, policy)
    if shortcut:
        return {"route": "one", "fast": fast, "open": fast[:1], "guarded": fast[:1]}
    page, evidence = verified_features(row, signal, fast)
    show = bool(page and probability(policy["models"]["verified_five"], evidence) >= policy["cutoffs"]["verified_five"])
    return {"route": "verify" if show else "withheld", "fast": fast, "open": page, "guarded": page if show else []}


def best_weights(rows):
    def objective(weights):
        observed = [hits(case, rank(row, weights)) for case, row, _ in rows]
        first, three, five = np.sum(observed, axis=0)
        return first + three + five, five, first
    return max(WEIGHTS, key=objective)


def example(case, row, signal, weights, omit=()):
    fast = rank(row, weights, omit)
    verify, features_slow = verified_features(row, signal, fast, omit)
    evidence = fast_features(row, fast, omit)
    targets = set(case["accept"]) - set(omit)
    return {"one": (evidence, int(bool(targets.intersection(fast[:1])))),
            "fast_five": (evidence, int(bool(targets.intersection(fast)))),
            "verified_five": (features_slow, int(bool(targets.intersection(verify))))}


def train(rows, weights):
    examples = []
    for case, row, signal in rows:
        examples.append(example(case, row, signal, weights))
        # For calibration only: remove all accepted IDs from these candidate lists and recompute
        # ranks, leads and features. This approximates a missing note at fixed corpus IDF.
        targets = set(case["accept"])
        if targets.intersection(chain(row["dense"], row["sparse"], signal["ids"])):
            examples.append(example(case, row, signal, weights, targets))
    models = {}
    for key in HEADS:
        x, y = zip(*(ex[key] for ex in examples), strict=True)
        models[key] = fit_logistic(np.asarray(x), np.asarray(y))
    return models


def one_cutoff(scores, correct, missing):
    for cut in sorted(set(scores)):
        chosen = scores >= cut
        if (chosen.sum() >= 30 and correct[chosen].mean() >= MIN_PRECISION_ONE and
                (chosen & missing).sum() <= int(MISSING_BUDGET * missing.sum())):
            return float(cut)
    return 1.01


def missing_cutoff(scores, missing, already):
    # Largest permitted number of pages for missing queries. Ties at the rejection boundary all abstain.
    budget = max(0, int(MISSING_BUDGET * missing.sum()) - int((already & missing).sum()))
    negatives = sorted(scores[missing & ~already], reverse=True)
    return float(np.nextafter(negatives[budget], np.inf)) if len(negatives) > budget else 0.0


def fit(args):
    corpus, data = bank(args.corpus, args.signals, args.wide)
    if corpus["version"] != DEV_VERSION or len(data) != 604:
        raise ValueError("Fit only on the designated 604 questions")
    folds = [int(hashlib.sha256(case["reference_doc"].encode()).hexdigest(), 16) % 5 for case, _, _ in data]
    scores = {key: np.zeros(len(data)) for key in HEADS}
    targets = {key: np.zeros(len(data), dtype=bool) for key in HEADS}
    fold_weights = []
    for fold in range(5):
        training = [row for i, row in enumerate(data) if folds[i] != fold]
        weights = best_weights(training)
        fold_weights.append(weights)
        models = train(training, weights)
        for i, (case, row, signal) in enumerate(data):
            if folds[i] == fold:
                item = example(case, row, signal, weights)
                for key, (evidence, target) in item.items():
                    scores[key][i] = probability(models[key], evidence)
                    targets[key][i] = target
    missing = np.asarray([not case["accept"] for case, _, _ in data])
    none = np.zeros(len(data), dtype=bool)
    cut_one = one_cutoff(scores["one"], targets["one"], missing)
    one = scores["one"] >= cut_one
    cutoffs = {"one": cut_one, "fast_five": missing_cutoff(scores["fast_five"], missing, none),
               "verified_five": missing_cutoff(scores["verified_five"], missing, one)}
    slow = ~one & (scores["verified_five"] >= cutoffs["verified_five"])
    weights = best_weights(data)
    write_policy(args.out, {"version": "wide-routing-v1", "dev_sha256": sha(args.corpus),
                            "dev_wide_sha256": sha(args.wide), "code_sha256": implementation(*FILES),
                            "weights": weights, "fold_weights": fold_weights,
                            "min_first_accuracy_dev": MIN_PRECISION_ONE, "missing_budget_dev": MISSING_BUDGET,
                            "cutoffs": cutoffs, "models": train(data, weights),
                            "dev_out_of_fold_calibration": {
                                "one_shown": int(one.sum()), "one_correct": int(targets["one"][one].sum()),
                                "cascade_hit5": int(targets["one"][one].sum() + targets["verified_five"][slow].sum()),
                                "cascade_missing_shown": int(((one | slow) & missing).sum()),
                                "missing": int(missing.sum()), "supported": int((~missing).sum())}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "signals", "wide", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    fit(parser.parse_args())
