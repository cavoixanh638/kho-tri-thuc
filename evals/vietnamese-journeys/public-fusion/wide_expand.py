"""Read extra whole-library candidates on difficult questions and grade the two visible pages."""

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys
from time import perf_counter

from encode_pool import ROOT, keyed, line, read, sha
from passage_rescue import timings
from replay import HERE, write
from terms import IndexTerms
from wide_evaluate import changes, summary
from wide_policy import FILES, bank, fast_decision, implementation, select


PROTOCOL = HERE / "wide-expand-protocol.json"
DEPTH = 2


def new_candidates(row, signal, policy):
    fast, shortcut, _ = fast_decision(row, policy)
    if shortcut:
        return []
    options = dict.fromkeys(row["dense"][:DEPTH] + row["sparse"][:DEPTH] + fast[:DEPTH])
    return [key for key in options if key not in signal["ids"]]


def apply_extra(row, signal, policy, extra_ids, extra_logits, terms, query):
    if len(extra_ids) != len(extra_logits) or not all(math.isfinite(v) for v in extra_logits):
        raise ValueError("Missing or invalid cross-encoder scores")
    if extra_ids:
        signal = {**signal, "ids": signal["ids"] + extra_ids, "logits": signal["logits"] + extra_logits,
                  "text_cover": signal["text_cover"] + [terms.features(query, key) for key in extra_ids]}
    result = select(row, signal, policy)
    if result["route"] == "one":
        result["open"] = result["fast"]
    return result


def inputs(args):
    protocol, policy = read(PROTOCOL), read(args.policy)
    if (sha(args.policy) != protocol["policy_sha256"] or protocol["source_depth"] != DEPTH or
            policy["code_sha256"] != implementation(*FILES)):
        raise ValueError("Unexpected frozen settings")
    corpus, rows = bank(args.corpus, args.signals, args.wide)
    header = {"policy_sha256": sha(args.policy), "protocol_sha256": sha(PROTOCOL),
              "implementation_sha256": implementation("wide_expand.py"),
              "corpus_sha256": sha(args.corpus), "wide_sha256": sha(args.wide), "signals_sha256": sha(args.signals)}
    return corpus, rows, policy, header


def collect(args):
    corpus, rows, policy, header = inputs(args)
    sys.path.insert(0, str(ROOT / "apps/backend"))
    from search import prepare_bge, reranking

    if (prepare_bge.MODEL_REVISION != read(PROTOCOL)["reranker_revision"] or
            not all(prepare_bge.matches_pin(args.model_dir / f, size, pin)
                    for f, (size, pin) in prepare_bge.MODEL_FILES.items())):
        raise ValueError("Expected the app's pinned local reranker")
    notes = {item["id"]: "\n".join(item[field] for field in ("title", "description", "note")
                                  if item.get(field))[:reranking.MAX_PASSAGE_CHARS] for item in corpus["items"]}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    output = args.out.with_suffix(".partial.jsonl")
    if not output.exists():
        output.write_bytes(line(header))
    stored = output.read_bytes()
    if not stored.endswith(b"\n"):
        stored = stored[:stored.rfind(b"\n") + 1]
        output.write_bytes(stored)
    records = stored.splitlines()
    if json.loads(records[0]) != header:
        raise ValueError("Inputs differ from checkpoint")
    done = keyed([json.loads(value) for value in records[1:]])
    model = None
    with output.open("ab") as stream:
        for i, (case, row, signal) in enumerate(rows, 1):
            key = case["id"]
            ids = new_candidates(row, signal, policy)
            if key in done:
                if done[key]["extra"] != ids:
                    raise ValueError("Candidate selection changed")
                continue
            scores, elapsed = [], 0.0
            if ids:
                if model is None:
                    model = reranking._BgeReranker(args.model_dir)
                    model.scores("tìm nguồn", ["ghi chú"])
                start = perf_counter()
                scores = [round(v, 6) for v in model.scores(case["query"].strip(), [notes[doc] for doc in ids])]
                elapsed = (perf_counter() - start) * 1000
            entry = {"id": key, "extra": ids, "logits": scores, "elapsed_ms": round(elapsed, 3)}
            stream.write(line(entry))
            stream.flush()
            done[key] = entry
            if i % 100 == 0:
                print(f"{i}/{len(rows)}", flush=True)
    if set(done) != {case["id"] for case, _, _ in rows}:
        raise ValueError("Incomplete or unrelated checkpoint")
    write(args.out, {**header, "rows": [done[case["id"]] for case, _, _ in rows]})


def evaluate(args):
    corpus, rows, policy, header = inputs(args)
    extra, primary = read(args.extra), read(args.primary)
    if (any(extra.get(key) != value for key, value in header.items()) or
            any(primary[k] != header[k] for k in ("corpus_sha256", "policy_sha256"))):
        raise ValueError("Extra pairs or primary pages used different inputs")
    indexed, primary_rows = keyed(extra["rows"]), keyed(primary["rows"])
    expected = {case["id"] for case, _, _ in rows}
    if indexed.keys() != expected or primary_rows.keys() != expected:
        raise ValueError("Incomplete pages")
    terms = IndexTerms(corpus["items"])
    groups = defaultdict(lambda: defaultdict(Counter))
    paired = defaultdict(lambda: defaultdict(Counter))
    routes = defaultdict(Counter)
    recovered = defaultdict(list)
    elapsed, receipts, pairs = [], [], 0
    for case, row, signal in rows:
        key = case["id"]
        item, baseline = indexed[key], primary_rows[key]["pages"]
        if item["extra"] != new_candidates(row, signal, policy):
            raise ValueError("Mismatch with blind selection")
        choice = apply_extra(row, signal, policy, item["extra"], item["logits"], terms, case["query"])
        if item["extra"]:
            pairs += len(item["extra"])
            elapsed.append(item["elapsed_ms"])
        pages = {"guarded": choice["guarded"], "open": choice["open"]}
        if any(len(page) > 5 or len(set(page)) != len(page) for page in pages.values()):
            raise ValueError("More than five distinct visible notes")
        routes[choice["route"]].update({"cases": 1, **summary(case, pages["guarded"])})
        if case["accept"] and not set(case["accept"]).intersection(baseline["universal"]):
            for lane, page in pages.items():
                if set(case["accept"]).intersection(page):
                    recovered[lane].append(key)
        for group in ("all", "dataset/" + case["dataset"], "kind/" + case["kind"]):
            for lane, page in pages.items():
                groups[group][lane].update(summary(case, page))
                for old in ("native" if "native" in baseline else "old_button", "early", "universal", "cascade", "cascade_open"):
                    paired[group][f"{old}_to_{lane}"].update(changes(case, baseline[old], page))
        receipts.append({"id": key, "route": choice["route"], "pages": pages})
    write(args.rows, {**header, "rows": receipts})
    write(args.out, {**header, "rows_sha256": sha(args.rows), "extra_sha256": sha(args.extra),
                     "groups": groups, "paired": paired, "routes": routes, "universal_misses_recovered": recovered,
                     "extra_pair_count": pairs, "extra_batches_ms": timings(elapsed)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for name, names, action in (("collect", ("model-dir",), collect),
                                ("grade", ("primary", "extra", "rows"), evaluate)):
        cmd = commands.add_parser(name)
        for field in ("corpus", "signals", "wide", "policy", "out", *names):
            cmd.add_argument("--" + field, required=True, type=Path)
        cmd.set_defaults(action=action)
    args = parser.parse_args()
    args.action(args)
