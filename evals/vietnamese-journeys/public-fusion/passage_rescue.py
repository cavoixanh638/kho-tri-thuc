"""Calibrate and replay a one-passage fallback after the base search withheld its page."""

import argparse
from collections import Counter
import hashlib
import math
from pathlib import Path
import re
import statistics
import unicodedata

from button_flow import keyed
from passage_scores import BASE_POLICY, MODEL_REVISION, bank_arguments, implementation, open_bank
from passage_index import PassageIndex
from replay import DEV_VERSION, RELEASES, bounded, hits, read, sha, write, write_policy


LANES = ("old", "new", "old_explore", "new_explore")
COVER_FLOORS = (0.25, 0.50, 0.75)
CODE = ("passage_scores.py", "passage_index.py", "passage_rescue.py")


def load_study(args):
    corpus, cases, signals, old = open_bank(args)
    measured = read(args.scores)
    if (measured["corpus_sha256"] != sha(args.corpus) or measured["signals_sha256"] != sha(args.signals)
            or measured["button_sha256"] != sha(args.app) or measured["base_policy_sha256"] != BASE_POLICY
            or measured["model_revision"] != MODEL_REVISION or measured["code_sha256"] != implementation(*CODE[:2])):
        raise ValueError("Passages do not match the frozen search inputs")
    scored = keyed(measured["cases"], "passage scores")
    eligible = {key for key, base in old.items() if base["clicked"] and not base["page"]}
    if scored.keys() != eligible:
        raise ValueError("Incomplete passage scores")
    items = {item["id"] for item in corpus["items"]}
    for key, row in scored.items():
        choices = row["choices"]
        doc_ids = {choice["doc"] for choice in choices}
        if not doc_ids <= items or len(doc_ids) != len(choices) or len(choices) > (2 if row["agree"] else 3):
            raise ValueError(f"Invalid candidate list for {key}")
        if any(not math.isfinite(c["logit"]) or not 0 <= c["coverage"] <= 1 for c in choices):
            raise ValueError(f"Invalid passage score for {key}")
        if any(not math.isfinite(row[k]) or row[k] < 0 for k in ("lookup_ms", "model_ms")):
            raise ValueError(f"Invalid timings for {key}")
    return corpus, cases, signals, old, scored, measured


def winner(row):
    return max(row["choices"], key=lambda c: (c["logit"], c["coverage"]), default=None)


def qualifies(choice, rule):
    return bool(rule and choice and choice["coverage"] >= rule["coverage"] and choice["logit"] >= rule["logit"])


def calibrate(examples):
    # A missing-source validation question must never gain a suggestion on the calibration set.
    best, rule = (0, 0, 0), None
    for coverage in COVER_FLOORS:
        bad_scores = [c["logit"] for case, c in examples if not case["accept"] and c and c["coverage"] >= coverage]
        logit = max(-2.0, (math.floor(max(bad_scores) * 2) + 1) / 2) if bad_scores else -2.0
        trial = {"coverage": coverage, "logit": logit}
        shown = [(case, c) for case, c in examples if qualifies(c, trial)]
        correct = sum(c["doc"] in case["accept"] for case, c in shown)
        score = (correct, correct - len(shown), coverage)
        if correct and score > best:
            best, rule = score, trial
    return rule


def totals_for_rule(examples, rule):
    picked = [(case, c) for case, c in examples if qualifies(c, rule)]
    return {"shown": len(picked), "correct": sum(c["doc"] in case["accept"] for case, c in picked),
            "missing_shown": sum(not case["accept"] for case, _ in picked)}


def fit(args):
    corpus, cases, _, _, scored, _ = load_study(args)
    if corpus["version"] != DEV_VERSION:
        raise ValueError("Select the rescue rule on the 604 questions only")
    examples = [(cases[k], winner(row)) for k, row in scored.items()]
    folds = [int(hashlib.sha256(case["reference_doc"].encode()).hexdigest(), 16) % 5 for case, _ in examples]
    oof = Counter()
    for group in range(5):
        train = [ex for ex, fold in zip(examples, folds) if fold != group]
        val = [ex for ex, fold in zip(examples, folds) if fold == group]
        oof.update(totals_for_rule(val, calibrate(train)))
    rule = calibrate(examples)
    write_policy(args.out, {"dev_sha256": RELEASES[DEV_VERSION], "dev_scores_sha256": sha(args.scores),
                            "base_policy_sha256": BASE_POLICY, "code_sha256": implementation(*CODE),
                            "rule": rule, "calibration": totals_for_rule(examples, rule),
                            "out_of_fold_with_frozen_base": oof})


def timings(values):
    if not values:
        return {"n": 0}
    ordered = sorted(values)
    return {"n": len(values), "mean": round(statistics.mean(values), 3),
            "median": round(statistics.median(values), 3), "p95": ordered[math.ceil(len(values) * .95) - 1]}


def metrics(case, page):
    gold = case["accept"]
    h1, h3, h5 = hits(case, page)
    return dict(hit1=h1, hit3=h3, hit5=h5, supported=int(bool(gold)), missing=int(not gold),
                missing_shown=int(not gold and bool(page)), missing_empty=int(not gold and not page),
                supported_empty=int(bool(gold) and not page))


def normalized(text):
    return " " + " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).casefold())) + " "


def evaluate(args):
    corpus, cases, signals, old, scored, measured = load_study(args)
    policy = read(args.policy)
    digest = sha(args.policy)
    if (digest != args.policy.with_suffix(".sha256").read_text().strip() or policy["code_sha256"] != implementation(*CODE)
            or policy["base_policy_sha256"] != BASE_POLICY or policy["dev_sha256"] != RELEASES[DEV_VERSION]
            or corpus["version"] == DEV_VERSION and policy["dev_scores_sha256"] != sha(args.scores)):
        raise ValueError("Unexpected rescue policy")
    index = PassageIndex(corpus["items"])
    counts = {lane: Counter() for lane in LANES}
    by_kind, receipts = {}, []
    paired = {lane: {str(k): Counter(gained=0, lost=0) for k in (1, 3, 5)} for lane in ("new", "new_explore")}
    recovery = Counter(shown=0, correct=0, wrong_with_source=0, missing_shown=0, correct_in_old_five=0,
                       correct_elsewhere_in_old_pool=0, correct_outside_old_pool=0, span_sources=0, span_in_passage=0)
    attempted_times, button_times, model_times = [], [], []
    scored_pairs = 0
    for key, case in cases.items():
        base = old[key]
        row = scored.get(key)
        choice = winner(row) if row else None
        rescued = qualifies(choice, policy["rule"])
        new, explore = base["page"], base["explore"]
        if rescued:
            doc = choice["doc"]
            new, explore = [doc], bounded([doc], base["explore"])
            match = index.search(case["query"]).get(doc)
            snippet = match.text if match else index.fallback(doc)
            if hashlib.sha256(snippet.encode()).hexdigest() != choice["passage_sha256"]:
                raise ValueError(f"Selected passage changed for {key}")
            recovery["shown"] += 1
            if doc in case["accept"]:
                recovery["correct"] += 1
                if doc in base["explore"]:
                    recovery["correct_in_old_five"] += 1
                elif doc in signals[key]["ids"]:
                    recovery["correct_elsewhere_in_old_pool"] += 1
                else:
                    recovery["correct_outside_old_pool"] += 1
                if case["dataset"] in ("mlqa", "xquad"):
                    recovery["span_sources"] += 1
                    recovery["span_in_passage"] += any(normalized(a) in normalized(snippet) for a in case["answers"] if a.strip())
            else:
                recovery["wrong_with_source" if case["accept"] else "missing_shown"] += 1
        extra_ms = 0.0
        if row:
            extra_ms = round(row["model_ms"] + row["lookup_ms"], 3)
            attempted_times.append(extra_ms)
            model_times.append(row["model_ms"])
            scored_pairs += len(row["choices"])
        if base["clicked"]:
            button_times.append(extra_ms)
        pages = {"old": base["page"], "new": new, "old_explore": base["explore"], "new_explore": explore}
        group = by_kind.setdefault(case["kind"], {lane: Counter() for lane in LANES})
        for lane, page in pages.items():
            result = metrics(case, page)
            counts[lane].update(result)
            group[lane].update(result)
        for lane, prior in (("new", "old"), ("new_explore", "old_explore")):
            for k, after, before in zip((1, 3, 5), hits(case, pages[lane]), hits(case, pages[prior])):
                paired[lane][str(k)].update(gained=int(after > before), lost=int(after < before))
        receipts.append({"id": key, "attempted": row is not None, "rescued": rescued, "new_page": new,
                         "new_explore": explore, "evidence_sha256": choice["passage_sha256"] if rescued else None})
    meta = {"corpus_sha256": sha(args.corpus), "policy_sha256": digest}
    write(args.out, {**meta, "counts": counts, "by_kind": by_kind, "paired": paired, "recovery": recovery,
                     "times_ms": {"attempts": timings(attempted_times), "all_button_clicks": timings(button_times),
                                  "model": timings(model_times), "pairs": scored_pairs, "index_build": measured["index_build_ms"]}})
    if args.receipt:
        write(args.receipt, {**meta, "rows": receipts})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    for name, handler in (("fit", fit), ("evaluate", evaluate)):
        cmd = sub.add_parser(name)
        bank_arguments(cmd)
        cmd.add_argument("--scores", type=Path, required=True)
        cmd.add_argument("--out", type=Path, required=True)
        if name == "evaluate":
            cmd.add_argument("--policy", type=Path, required=True)
            cmd.add_argument("--receipt", type=Path)
        cmd.set_defaults(handler=handler)
    args = parser.parse_args()
    args.handler(args)
