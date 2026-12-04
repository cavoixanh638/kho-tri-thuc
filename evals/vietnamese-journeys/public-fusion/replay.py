"""Build candidate signals, calibrate on 604 queries, and evaluate a frozen retrieval policy."""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics

import numpy as np

from encode_pool import APP_DEPTH, QLVB_DEPTH, candidates, keyed, read, sha
from terms import IndexTerms


HERE = Path(__file__).resolve().parent
MODES = ("default", "app", "qlvb", "three_plus_two", "one_plus_qlvb", "promote_within_five",
         "reranked", "coverage_gate", "strict_gate")
FEATURES = ("top_logit", "logit_lead", "query_coverage", "vocabulary_coverage", "best_five_coverage", "both_top_five")
DEV_VERSION = "public-vi-20261128-1"
HOLDOUT_VERSION = "public-vi-1000-v1"
RELEASES = {
    DEV_VERSION: "feb9dca5b9f0ce1b8cdd26784f3acacb4f6d34fab1f3372cbfaede92c7eec301",
    HOLDOUT_VERSION: "55e801155d4da1c525283921560ba8d85237259a58c78ad3b98245353ec042ec",
}
DEPTHS = (1, 3, 5)


def serialized(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_suffix(path.suffix + ".pending")
    pending.write_bytes(serialized(data))
    pending.replace(path)


def bounded(*parts):
    return list(dict.fromkeys(key for part in parts for key in part))[:5]


def three_plus_two(app, native):
    first = app[:3]
    extra = [key for key in native if key not in first][:2]
    return first + extra + [key for key in app[3:5] if key not in extra][:2-len(extra)]


def extract(args):
    digest = sha(args.corpus)
    corpus, stock, native = read(args.corpus), read(args.app), read(args.qlvb)
    with args.bge.open(encoding="utf-8") as stream:
        header = json.loads(next(stream))
        encoded = keyed([json.loads(line) for line in stream])
    if (header["corpus_sha256"] != digest or stock["corpus"]["sha256"] != digest
            or native["corpus_sha256"] != digest or header["app_sha256"] != sha(args.app)
            or header["qlvb_sha256"] != sha(args.qlvb)
            or (header["app_depth"], header["qlvb_depth"]) != (APP_DEPTH, QLVB_DEPTH)):
        raise ValueError("Unmatched corpus or candidate receipts")
    cases, app, qlvb = keyed(corpus["cases"]), keyed(stock["results"]), keyed(native["cases"])
    if cases.keys() != app.keys() or cases.keys() != encoded.keys() or cases.keys() != qlvb.keys():
        raise ValueError("Incomplete source receipts")
    index = IndexTerms(corpus["items"])
    rows = []
    for key, case in cases.items():
        stock_row, native_row, scores = app[key], qlvb[key], encoded[key]
        pool = candidates(stock_row, native_row)
        if scores["ids"] != pool or len(pool) != len(scores["logits"]):
            raise ValueError(f"Unmatched BGE scores for {key}")
        page = stock_row["expanded"] if stock_row["offered"] else stock_row["default"]
        rows.append({
            "id": key, "default": stock_row["default"]["ids"][:5], "app": page["ids"][:25],
            "qlvb": native_row["ranked"][:25], "ids": pool, "logits": scores["logits"],
            "text_cover": [index.features(case["query"], doc) for doc in pool],
            "rerank_ms": scores["elapsed_ms"],
        })
    write(args.out, {"corpus_sha256": digest, "version": corpus["version"], "bge_receipt_sha256": sha(args.bge),
                     "bge_model_revision": header["revision"], "cases": rows})


def load_benchmark(corpus_path, signals_path):
    corpus, signals = read(corpus_path), read(signals_path)
    cases = keyed(corpus["cases"])
    rows = keyed(signals["cases"])
    if (sha(corpus_path) != signals["corpus_sha256"] or signals["version"] != corpus["version"]
            or RELEASES.get(corpus["version"]) != signals["corpus_sha256"] or cases.keys() != rows.keys()):
        raise ValueError("Signals do not belong to this benchmark")
    items = {item["id"] for item in corpus["items"]}
    for row in rows.values():
        for lane in ("default", "app", "qlvb", "ids"):
            ids = row[lane]
            if len(ids) != len(set(ids)) or not set(ids) <= items:
                raise ValueError("Invalid candidate list")
        if (row["ids"] != list(dict.fromkeys(row["qlvb"][:QLVB_DEPTH] + row["app"][:APP_DEPTH]))
                or not len(row["ids"]) == len(row["logits"]) == len(row["text_cover"])
                or not all(math.isfinite(x) for x in row["logits"])
                or any(len(pair) != 2 or not all(0 <= v <= 1 for v in pair) for pair in row["text_cover"])):
            raise ValueError("Invalid stored signals")
    return corpus, signals, [(case, rows[key]) for key, case in cases.items()]


def reranked(row, app_weight, qlvb_weight):
    a = {key: 1 / math.sqrt(i) for i, key in enumerate(row["app"], 1)}
    q = {key: 1 / math.sqrt(i) for i, key in enumerate(row["qlvb"], 1)}
    scores = {key: raw + app_weight * a.get(key, 0) + qlvb_weight * q.get(key, 0)
              for key, raw in zip(row["ids"], row["logits"], strict=True)}
    return sorted(scores, key=scores.get, reverse=True)[:5]


def features(row, ranked):
    if not ranked:
        return [-20, 0, 0, 0, 0, 0]
    lead = ranked[0]
    logits = dict(zip(row["ids"], row["logits"], strict=True))
    cover = dict(zip(row["ids"], row["text_cover"], strict=True))
    logit = logits[lead]
    next_best = max((value for key, value in logits.items() if key != lead), default=logit)
    return [logit, min(8, max(-8, logit - next_best)), *cover[lead],
            max(cover[key][0] for key in ranked), int(lead in row["app"][:5] and lead in row["qlvb"][:5])]


def fit_logistic(x, y):
    # Six fixed features. Standardization, ridge penalty and fold assignment never see the test bank.
    mean, scale = x.mean(axis=0), np.maximum(x.std(axis=0), 1e-6)
    covariates = np.column_stack([np.ones(len(x)), (x - mean) / scale])
    weights = np.zeros(covariates.shape[1])
    penalty = np.diag([0] + [4.0] * x.shape[1])
    for _ in range(40):
        probs = 1 / (1 + np.exp(-np.clip(covariates @ weights, -35, 35)))
        gradient = covariates.T @ (probs - y) + penalty @ weights
        hessian = covariates.T @ (covariates * (probs * (1 - probs))[:, None]) + penalty
        step = np.linalg.solve(hessian, gradient)
        weights -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return {"mean": mean.tolist(), "scale": scale.tolist(), "weights": weights.tolist()}


def confidence(x, model):
    standardized = (np.asarray(x) - model["mean"]) / model["scale"]
    z = standardized @ model["weights"][1:] + model["weights"][0]
    return 1 / (1 + np.exp(-np.clip(z, -35, 35)))


def hits(case, ids):
    gold = set(case["accept"])
    return tuple(int(bool(gold.intersection(ids[:depth]))) for depth in DEPTHS)


def base_lanes(row):
    app, qlvb = row["app"], row["qlvb"]
    five = qlvb[:5]
    promote = bounded(app[:1], five) if app and app[0] in five else five
    return {"default": row["default"], "app": app[:5], "qlvb": qlvb[:5],
            "three_plus_two": three_plus_two(app, qlvb), "one_plus_qlvb": bounded(app[:1], qlvb, app[1:]),
            "promote_within_five": promote}


def code_pins():
    return {f: hashlib.sha256((HERE / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for f in ("replay.py", "terms.py", "encode_pool.py")}


def write_policy(path, policy):
    digest = hashlib.sha256(serialized(policy)).hexdigest()
    lock = path.with_suffix(".sha256")
    if (path.exists() and sha(path) != digest) or (lock.exists() and lock.read_text().strip() != digest):
        raise ValueError("This policy path is frozen; use a new output path for a different experiment")
    write(path, policy)
    if not lock.exists():
        with lock.open("x", encoding="ascii", newline="\n") as stream:
            stream.write(digest + "\n")


def fit(args):
    corpus, signals, cases = load_benchmark(args.corpus, args.signals)
    if corpus["version"] != DEV_VERSION or len(cases) != 604:
        raise ValueError("Calibration requires the designated 604-case bank")
    tested = {}
    for aw in (0, 1, 3):
        for qw in (0, 1, 3):
            positions = [reranked(row, aw, qw) for _, row in cases]
            tested[aw, qw] = (
                np.asarray([hits(case, page) for (case, _), page in zip(cases, positions)], dtype=int),
                np.asarray([features(row, page) for (_, row), page in zip(cases, positions)]),
                np.asarray([bool(page) for page in positions]),
            )

    def select_weights(mask):
        def objective(weights):
            h1, h3, h5 = tested[weights][0][mask].sum(axis=0)
            return h1 + h3 + h5, h5, h1, -sum(weights)
        return max(tested, key=objective)

    # Questions whose gold is a shared note stay together inside development cross-validation.
    folds = np.asarray([int(hashlib.sha256(c["reference_doc"].encode()).hexdigest(), 16) % 5 for c, _ in cases])
    oof = np.empty(len(cases))
    results = np.zeros((len(cases), 3), dtype=int)
    usable = np.zeros(len(cases), dtype=bool)
    fold_receipts = []
    for i in range(5):
        train, val = folds != i, folds == i
        weights = select_weights(train)
        correct, x, has_candidates = tested[weights]
        oof[val] = confidence(x[val], fit_logistic(x[train], correct[train, 2]))
        results[val], usable[val] = correct[val], has_candidates[val]
        fold_receipts.append({"fold": i, "validation_cases": int(val.sum()), "rank_weights": list(weights)})
    missing = np.asarray([not c["accept"] for c, _ in cases])
    old = {"default": [], "app": [], "qlvb": [], "three_plus_two": []}
    max_fp = 0
    for case, row in cases:
        lists = base_lanes(row)
        for lane in old:
            old[lane].append(hits(case, lists[lane]))
        max_fp += int(not case["accept"] and bool(lists["default"]))
    floors = np.max([np.sum(values, axis=0) for values in old.values()], axis=0)
    decisions = []
    for threshold in sorted(set([0., 1., *oof.tolist()])):
        show = (oof >= threshold) & usable
        h1, h3, h5 = map(int, results[show].sum(axis=0))
        fp = int((missing & show).sum())
        decisions.append((threshold, fp, h1, h3, h5))
    protective = [r for r in decisions if r[1] <= max_fp]
    strict = max(protective, key=lambda r: (r[4], r[2], r[3], -r[1], -r[0]))
    preserving = [r for r in decisions if all(v >= f for v, f in zip(r[2:], floors))]
    coverage = min(preserving, key=lambda r: (r[1], -r[4], -r[2], -r[3], r[0])) if preserving else decisions[0]
    aw, qw = select_weights(np.ones(len(cases), dtype=bool))
    correct, x, _ = tested[aw, qw]
    model = fit_logistic(x, correct[:, 2])
    write_policy(args.out, {"dev_version": DEV_VERSION, "dev_corpus_sha256": signals["corpus_sha256"],
                     "dev_signals_sha256": sha(args.signals), "features": list(FEATURES),
                     "code_sha256": code_pins(), "python": platform.python_version(), "numpy": np.__version__,
                     "app_weight": aw, "qlvb_weight": qw, "gate_model": model,
                     "coverage_threshold": coverage[0], "strict_threshold": strict[0],
                     "oof": {"folds": fold_receipts, "baseline_hit_floors": floors.tolist(), "default_missing_shown": max_fp,
                             "coverage": list(coverage), "strict": list(strict), "coverage_feasible": bool(preserving)}})


def evaluate(args):
    corpus, signals, cases = load_benchmark(args.corpus, args.signals)
    config = read(args.config)
    frozen_hash = args.policy_sha256 or args.config.with_suffix(".sha256").read_text(encoding="ascii").strip()
    if (sha(args.config) != frozen_hash or config["features"] != list(FEATURES)
            or config["dev_version"] != DEV_VERSION or config["dev_corpus_sha256"] != RELEASES[DEV_VERSION]
            or config["code_sha256"] != code_pins()):
        raise ValueError("Unexpected calibration policy")
    if corpus["version"] == DEV_VERSION and config["dev_signals_sha256"] != sha(args.signals):
        raise ValueError("Development corpus or scores changed since calibration")
    if corpus["version"] not in (DEV_VERSION, HOLDOUT_VERSION):
        raise ValueError("Unknown evaluation corpus")
    counts = {}
    receipts = []
    for case, row in cases:
        lists = base_lanes(row)
        page = reranked(row, config["app_weight"], config["qlvb_weight"])
        prob = float(confidence(features(row, page), config["gate_model"]))
        lists["reranked"] = page
        lists["coverage_gate"] = page if prob >= config["coverage_threshold"] else []
        lists["strict_gate"] = page if prob >= config["strict_threshold"] else []
        receipts.append({"id": case["id"], "confidence": round(prob, 8), **lists})
        for group in ("all", "kind/" + case["kind"], "dataset/" + case["dataset"]):
            stats = counts.setdefault(group, {name: Counter() for name in MODES})
            for lane, ids in lists.items():
                entry = stats[lane]
                h1, h3, h5 = hits(case, ids)
                entry.update(questions=1, supported=int(bool(case["accept"])), missing=int(not case["accept"]),
                             hit1=h1, hit3=h3, hit5=h5, missing_shown=int(not case["accept"] and bool(ids)),
                             missing_empty=int(not case["accept"] and not ids),
                             supported_empty=int(bool(case["accept"]) and not ids),
                             shown_without_reference=int(bool(ids) and not h5))
    elapsed = sorted(row["rerank_ms"] for _, row in cases if row["ids"])
    pairs = {}
    for lane in ("one_plus_qlvb", "promote_within_five", "reranked", "coverage_gate", "strict_gate"):
        for base in ("app", "qlvb", "three_plus_two"):
            changes = Counter()
            for (case, _), receipt in zip(cases, receipts):
                if case["accept"]:
                    old, new = hits(case, receipt[base])[2], hits(case, receipt[lane])[2]
                    changes.update(gained=int(new > old), lost=int(new < old))
            pairs[f"{lane}_vs_{base}"] = changes
    write(args.out, {"version": corpus["version"], "corpus_sha256": signals["corpus_sha256"],
                     "policy_sha256": sha(args.config), "signals_sha256": sha(args.signals),
                     "counts": counts, "paired_hit5": pairs,
                     "bge_model_only": {"timed_calls": len(elapsed), "median_ms": statistics.median(elapsed),
                                        "p95_ms": elapsed[math.ceil(.95*len(elapsed))-1],
                                        "pairs": sum(len(r["ids"]) for _, r in cases)}})
    if args.positions:
        write(args.positions, receipts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    for command, fields, handler in [
        ("extract", ("corpus","app","qlvb","bge","out"), extract),
        ("fit", ("corpus","signals","out"), fit),
        ("evaluate", ("corpus","signals","config","out"), evaluate),
    ]:
        cmd = sub.add_parser(command)
        for field in fields:
            cmd.add_argument("--" + field, required=True, type=Path)
        if command == "evaluate":
            cmd.add_argument("--positions", type=Path)
            cmd.add_argument("--policy-sha256", help="Previously locked policy digest (defaults to its .sha256 sidecar)")
        cmd.set_defaults(handler=handler)
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
