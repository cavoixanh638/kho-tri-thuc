"""Grade frozen predictions from the original question against both published five-note pages."""

import argparse
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

from encode_pool import keyed, read, sha
from replay import HERE, RELEASES, hits, write
from wide_evaluate import changes, summary


def paired_probability(gain, loss):
    n = gain + loss
    return min(1.0, 2 * sum(comb(n, j) for j in range(min(gain, loss) + 1)) / (2 ** n))


def grade(args):
    corpus = read(args.corpus)
    cases = keyed(corpus["cases"])
    n = len(cases)
    corpus_hash = sha(args.corpus)
    if RELEASES.get(corpus["version"]) != corpus_hash:
        raise ValueError("Unknown evaluation bank")
    predictions = read(args.predictions)
    current, earlier = read(args.baseline), read(args.previous)
    if (predictions["corpus_sha256"] != corpus_hash or current["corpus_sha256"] != corpus_hash or
            earlier["corpus_sha256"] != corpus_hash or
            predictions["protocol_sha256"] != sha(HERE / "context-protocol.json") or
            predictions["inputs_sha256"]["baseline"] != sha(args.baseline) or
            predictions["inputs_sha256"]["previous"] != sha(args.previous) or
            sha(args.baseline) != read(HERE / f"wide-expanded-{n}.json")["rows_sha256"] or
            sha(args.previous) != read(HERE / f"wide-summary-{n}.json")["rows_sha256"]):
        raise ValueError("Mismatched assessment inputs")
    new, base, historical = (keyed(blob["rows"]) for blob in (predictions, current, earlier))
    if any(mapping.keys() != cases.keys() for mapping in (new, base, historical)):
        raise ValueError("Missing questions")
    docs = {item["id"] for item in corpus["items"]}
    groups = defaultdict(lambda: defaultdict(Counter))
    paired = defaultdict(lambda: defaultdict(Counter))
    ids = defaultdict(lambda: {"gained": [], "lost": []})
    latest_misses = []
    for key, case in cases.items():
        route = base[key]["route"]
        pages = {"latest": base[key]["pages"]["open"], "historical": historical[key]["pages"]["universal"],
                 **new[key]["pages"]}
        if (set(pages) != {"latest", "historical", "merge_only", "deep_text", "deep_context"} or
                route != new[key]["route"] or
                any(len(page) > 5 or len(set(page)) != len(page) or not set(page) <= docs for page in pages.values()) or
                any(pages[lane][:3] != pages["latest"][:3] for lane in new[key]["pages"])):
            raise ValueError("Invalid or unpaired candidate page")
        if case["accept"] and not hits(case, pages["latest"])[-1]:
            gold = set(case["accept"])
            latest_misses.append({"id": key, "dataset": case["dataset"], "route": route,
                                  "new_rank": next((i for i, doc in enumerate(pages["deep_context"], 1) if doc in gold), None)})
        for group in ("all", "source/" + case["dataset"], "kind/" + case["kind"], "route/" + route):
            for lane, page in pages.items():
                groups[group][lane].update(summary(case, page))
            for before, after in (("latest", "merge_only"), ("latest", "deep_text"), ("latest", "deep_context"),
                                  ("historical", "deep_context"), ("deep_text", "deep_context"),
                                  ("merge_only", "deep_context")):
                pair = before + "_to_" + after
                delta = changes(case, pages[before], pages[after])
                paired[group][pair].update(delta)
                if group == "all":
                    if delta["gain5"]:
                        ids[pair]["gained"].append(key)
                    if delta["loss5"]:
                        ids[pair]["lost"].append(key)
    stats = {}
    for pair, changeset in paired["all"].items():
        g, l = changeset["gain5"], changeset["loss5"]
        if len(ids[pair]["gained"]) != g or len(ids[pair]["lost"]) != l:
            raise ValueError("Incorrect paired totals")
        stats[pair] = {"net": g-l, "paired_exact_p": paired_probability(g, l)}
    write(args.out, {"corpus_sha256": corpus_hash, "predictions_sha256": sha(args.predictions),
                     "protocol_sha256": predictions["protocol_sha256"], "groups": groups, "paired": paired,
                     "paired_ids": ids, "paired_statistics": stats, "latest_misses": latest_misses})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "baseline", "previous", "predictions", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    grade(parser.parse_args())
