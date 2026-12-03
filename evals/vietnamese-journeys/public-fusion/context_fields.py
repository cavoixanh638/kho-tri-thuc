"""Retrieve notes by body and capture-time page context; fit the field weight on unrelated websites."""

import argparse
from collections import Counter
from math import fsum, log1p
from pathlib import Path
from urllib.parse import urlsplit

from encode_pool import keyed, read, sha
from passage_index import PassageIndex, _terms
from replay import hits, write, write_policy
from source_context import items_sha256, pathname_context
from terms import tokens


FIELD_WEIGHTS = (0, 1, 2, 4)
DEPTH = 25


def bigrams(words):
    return set(zip(words, words[1:]))


def resembles_question(question_words, path_words):
    # Exclude duplicate or near-copy question titles from the added evidence, for every
    # query and note, before any ranking. Keep meaningful matches to just the subject.
    if not question_words or not path_words:
        return False
    if " " + " ".join(question_words) + " " in " " + " ".join(path_words) + " ":
        return True
    question_pairs = bigrams(question_words)
    return len(question_pairs) >= 2 and len(question_pairs & bigrams(path_words)) >= 0.8 * len(question_pairs)


class SourceFields:
    def __init__(self, items, paths):
        self.body = PassageIndex(items)
        self.paths = {}
        frequencies = Counter()
        for item in items:
            key = item["id"]
            path = paths.get(key, "")
            words = tokens(path)
            bag = set(_terms(path))
            if bag:
                self.paths[key] = (words, bag, bigrams(words))
            text = " ".join(str(item.get(f) or "") for f in ("title", "description", "note"))
            frequencies.update(set(_terms(text)) | bag)
        self.weights = {word: log1p((len(items) + 1) / (count + 1)) for word, count in frequencies.items()}
        self.unseen = log1p(len(items) + 1)

    def lookup(self, query):
        words = tokens(query)
        terms = set(_terms(query))
        weights = {word: self.weights.get(word, self.unseen) for word in sorted(terms)}
        total = fsum(weights.values())
        pairs = bigrams(words)
        path_scores, copies = {}, []
        for key, (path_words, bag, path_pairs) in self.paths.items():
            if resembles_question(words, path_words):
                copies.append(key)
                continue
            overlap = terms & bag
            if len(overlap) < 2:
                continue
            mass = fsum(weights[w] for w in sorted(overlap))
            phrase = fsum(min(weights.get(a, 0), weights.get(b, 0)) for a, b in sorted(pairs & path_pairs))
            path_scores[key] = (mass + phrase, mass / total)
        body = {key: value.score for key, value in self.body.search(query).items()}
        return body, path_scores, copies


def ranked(body, path_scores, weight):
    scores = dict(body)
    if weight:
        for key, (field, _) in path_scores.items():
            scores[key] = scores.get(key, 0.0) + weight * field
    return sorted(scores, key=lambda key: (-scores[key], key))[:DEPTH]


def fit(args):
    corpus, urls = read(args.corpus), read(args.context)
    if (corpus["version"] in {"public-vi-1000-v1", "public-vi-20261128-1"} or
            set(urls) != {d["id"] for d in corpus["items"]} or len(corpus["cases"]) != 300):
        raise ValueError("Expected the dedicated, disjoint 300-question development bank")
    index = SourceFields(corpus["items"], {key: pathname_context(urlsplit(url).path) for key, url in urls.items()})
    totals = {weight: [0, 0, 0] for weight in FIELD_WEIGHTS}
    for case in corpus["cases"]:
        body, paths, _ = index.lookup(case["query"])
        for weight in FIELD_WEIGHTS:
            page = ranked(body, paths, weight)
            totals[weight] = [a + b for a, b in zip(totals[weight], hits(case, page), strict=True)]
    weight = max(FIELD_WEIGHTS, key=lambda w: (totals[w][2], totals[w][0] + totals[w][1], -w))
    write_policy(args.out, {"version": "capture-path-field-v1", "dev_sha256": sha(args.corpus),
                            "dev_links_sha256": sha(args.context), "weights_top1_3_5": totals, "weight": weight})


def collect(args):
    corpus, mapping, policy = read(args.corpus), read(args.context), read(args.policy)
    paths = keyed(mapping["rows"])
    if (mapping["items_sha256"] != items_sha256(corpus["items"]) or
            set(paths) != {doc["id"] for doc in corpus["items"]} or
            args.policy.with_suffix(".sha256").read_text().strip() != sha(args.policy)):
        raise ValueError("Context or weights do not match the index")
    index = SourceFields(corpus["items"], {key: row["context"] for key, row in paths.items()})
    rows = []
    for question in corpus["cases"]:
        body, scores, copies = index.lookup(question["query"])
        order = ranked(body, scores, policy["weight"])
        source_order = sorted(scores, key=lambda key: (-scores[key][0], key))[:DEPTH] if policy["weight"] else []
        rows.append({"id": question["id"], "ranked": order, "body": ranked(body, {}, 0),
                     "path_only": source_order, "coverage": {k: v[1] for k, v in scores.items()},
                     "masked_paths": copies})
    write(args.out, {"corpus_sha256": sha(args.corpus), "context_sha256": sha(args.context),
                     "policy_sha256": sha(args.policy), "weight": policy["weight"], "rows": rows})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(required=True)
    for name, action in (("fit", fit), ("collect", collect)):
        cmd = cmds.add_parser(name)
        for arg in ("corpus", "context", "out", *(("policy",) if name == "collect" else ())):
            cmd.add_argument("--" + arg, required=True, type=Path)
        cmd.set_defaults(action=action)
    args = parser.parse_args()
    args.action(args)
