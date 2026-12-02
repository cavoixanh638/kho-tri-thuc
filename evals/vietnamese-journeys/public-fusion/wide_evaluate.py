"""Grade frozen whole-library and two-stage policies on identical, at-most-five-source pages."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from encode_pool import keyed, read, sha
from passage_rescue import metrics
from passage_scores import implementation
from replay import DEV_VERSION, HERE, RELEASES, write
from wide_policy import FILES, bank, probability, select
from wide_search import fast_features


PRIOR_RECEIPTS = {604: "f91f3fa38b2d1df34bf51b6aae354c4e2e2091cafb9eb6a93844fa7e20788151",
                  1000: "5c009c4bbebef5cde863818ea700e09c5ceac267e81d9deaabc3f703a4f27e45"}


def summary(case, page):
    counts = metrics(case, page)
    counts["shown"] = int(bool(page))
    counts["notes_shown"] = len(page)
    counts["supported_wrong_page"] = int(bool(case["accept"]) and bool(page) and not counts["hit5"])
    return counts


def changes(case, before, after):
    gold = set(case["accept"])
    result = Counter()
    for depth in (1, 3, 5):
        old = bool(gold.intersection(before[:depth]))
        new = bool(gold.intersection(after[:depth]))
        result[f"gain{depth}"] = int(new and not old)
        result[f"loss{depth}"] = int(old and not new)
    result["extra_missing_shown"] = int(not gold and not before and bool(after))
    result["fewer_missing_shown"] = int(not gold and bool(before) and not after)
    return result


def evaluate(args):
    policy = read(args.policy)
    digest = sha(args.policy)
    if (digest != args.policy.with_suffix(".sha256").read_text().strip() or
            policy["dev_sha256"] != RELEASES[DEV_VERSION] or policy["code_sha256"] != implementation(*FILES)):
        raise ValueError("Retrieval policy or its implementation differs from the lock")
    corpus, rows = bank(args.corpus, args.signals, args.wide)
    if corpus["version"] == DEV_VERSION and policy["dev_wide_sha256"] != sha(args.wide):
        raise ValueError("Development inputs differ from the lock")
    prior = read(args.prior)
    if (prior["corpus_sha256"] != sha(args.corpus) or prior["signals_sha256"] != sha(args.signals) or
            sha(args.prior) != PRIOR_RECEIPTS[len(rows)]):
        raise ValueError("Mismatched historical pages")
    prior_rows = keyed(prior["rows"])
    ids = {r[0]["id"] for r in rows}
    if prior_rows.keys() != ids:
        raise ValueError("Historical pages are incomplete")
    native = {}
    if args.native:
        raw = read(args.native)
        if raw["action"] != "api" or raw["corpus_sha256"] != sha(args.corpus):
            raise ValueError("Mismatched native API receipt")
        native = keyed(raw["rows"])
        if native.keys() != ids or sha(args.native) != read(HERE / "detail-summary-1000.json")["native_sha256"]:
            raise ValueError("Native API pages differ from the published run")
    elif corpus["version"] != DEV_VERSION:
        raise ValueError("The 1,000-question comparison requires native API pages")

    doc_ids = {item["id"] for item in corpus["items"]}
    by_group = defaultdict(lambda: defaultdict(Counter))
    paired = defaultdict(lambda: defaultdict(Counter))
    route_counts = defaultdict(Counter)
    fixed = defaultdict(list)
    receipts = []
    for case, row, signal in rows:
        key = case["id"]
        choice = select(row, signal, policy)
        fast = choice["fast"]
        evidence = fast_features(row, fast)
        accept_fast = probability(policy["models"]["fast_five"], evidence) >= policy["cutoffs"]["fast_five"]
        pages = {"default": signal["default"], "early": prior_rows[key]["early"],
                 "universal": prior_rows[key]["universal"], "qlvb": signal["qlvb"][:5],
                 "old_button": signal["app"][:5], "fast": fast, "fast_guarded": fast if accept_fast else [],
                 "cascade": choice["guarded"], "cascade_open": choice["open"]}
        if native:
            pages["native"] = native[key]["pages"]["base"]
            if pages["default"] != native[key]["pages"]["default"]:
                raise ValueError(f"Historical default mismatch for {key}")
        if any(len(page) > 5 or len(set(page)) != len(page) or not set(page) <= doc_ids for page in pages.values()):
            raise ValueError(f"Invalid page for {key}")
        route = choice["route"]
        route_counts[route].update({"cases": 1, **summary(case, pages["cascade"])})
        if case["accept"] and not set(case["accept"]).intersection(pages["universal"]):
            for lane, page in pages.items():
                if set(case["accept"]).intersection(page):
                    fixed[lane].append(key)
        for group in ("all", "dataset/" + case["dataset"], "kind/" + case["kind"]):
            for lane, page in pages.items():
                by_group[group][lane].update(summary(case, page))
            for old in (("native",) if native else ("old_button",)) + ("early", "universal", "qlvb"):
                for new in ("fast", "fast_guarded", "cascade", "cascade_open"):
                    paired[group][old + "_to_" + new].update(changes(case, pages[old], pages[new]))
        receipts.append({"id": key, "route": route, "pages": pages})
    write(args.rows, {"policy_sha256": digest, "corpus_sha256": sha(args.corpus), "rows": receipts})
    write(args.out, {"version": corpus["version"], "corpus_sha256": sha(args.corpus),
                     "policy_sha256": digest, "wide_sha256": sha(args.wide), "rows_sha256": sha(args.rows),
                     "prior_sha256": sha(args.prior), "native_sha256": sha(args.native) if native else None,
                     "groups": by_group, "paired": paired, "routes": route_counts, "universal_misses_recovered": fixed})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("policy", "corpus", "signals", "wide", "prior", "native", "rows", "out"):
        parser.add_argument("--" + name, required=name != "native", type=Path)
    evaluate(parser.parse_args())
