"""Retrieve from deeper text and capture-time path evidence using only the original query."""

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from encode_pool import ROOT, keyed, line, read, sha
from replay import HERE, RELEASES, write


PROTOCOL = HERE / "context-protocol.json"
BLIND_ARMS = ("deep_text", "deep_context")
BATCH = 8


def unique(*parts):
    return list(dict.fromkeys(key for part in parts for key in part))


def cold_candidates(row, arm, policy, token_order=None):
    if row["route"] == "one":
        return []
    known = row["old_scores"]
    context = arm == "deep_context" and row["weight"] != 0
    field = row["field"]
    def unseen(lane, number):
        return [key for key in lane if key not in known][:number]
    choices = unique(unseen(field["ranked" if context else "body"], policy["field_choices"]),
                     unseen(row["signal"]["qlvb"], policy["semantic_choices"]),
                     unseen(field["path_only"], policy["path_choices"]) if context else [])
    if token_order is not None:
        choices = unique(choices, unseen(token_order, policy["token_choices"][row["route"]]))
    return choices


def token_order(row, arm):
    field, signal, wide = row["field"], row["signal"], row["wide"]
    scope = set(unique(signal["qlvb"], signal["app"], wide["dense"], wide["sparse"], field["body"],
                       row["base"], row["historical"], list(row["old_scores"])))
    if arm == "deep_context" and row["weight"] != 0:
        scope.update(field["ranked"])
        scope.update(field["path_only"][:5])
    available = row["token"]["ranked"]
    # Filter the common score table before calculating any rank-dependent bonus.
    # Previously read and latest-extra notes can fall below top 25 in every lane.
    required = scope - set(row["old_scores"])
    if not required.issubset(available):
        raise ValueError(f"Incomplete per-token matches for {row['id']}: {len(required - set(available))}")
    return [key for key in available if key in scope]


def gather(args):
    policy = read(PROTOCOL)
    corpus = read(args.corpus)
    if RELEASES.get(corpus["version"]) != sha(args.corpus):
        raise ValueError("Expected a frozen question bank")
    # Drop every assessment field other than the question and the opaque join ID.
    queries = {case["id"]: case["query"].strip() for case in corpus["cases"]}
    if len(queries) != len(corpus["cases"]):
        raise ValueError("Duplicate question")
    n = len(queries)
    wide_meta = read(HERE / f"wide-summary-{n}.json")
    opened_meta = read(HERE / f"wide-expanded-{n}.json")
    paths = {"signals": args.signals, "wide": args.wide, "baseline": args.baseline,
             "previous": args.previous, "extra": args.extra, "fields": args.fields}
    if args.tokens:
        paths["tokens"] = args.tokens
    blobs = {name: read(path) for name, path in paths.items()}
    pins = {"signals": opened_meta["signals_sha256"], "wide": wide_meta["wide_sha256"],
            "baseline": opened_meta["rows_sha256"], "previous": wide_meta["rows_sha256"],
            "extra": opened_meta["extra_sha256"]}
    for name, expected in pins.items():
        if sha(paths[name]) != expected:
            raise ValueError("Input differs from published reference: " + name)
    if (blobs["fields"]["policy_sha256"] != policy["field_policy_sha256"] or
            any(blob.get("corpus_sha256") != sha(args.corpus) for blob in blobs.values())):
        raise ValueError("Incompatible question bank or field policy")
    maps = {name: keyed(blob["cases" if name == "signals" else "rows"]) for name, blob in blobs.items()}
    if any(table.keys() != queries.keys() for table in maps.values()):
        raise ValueError("Incomplete query coverage")
    notes = {d["id"]: "\n".join(d[f] for f in ("title", "description", "note") if d.get(f))[:8192]
             for d in corpus["items"]}
    rows = []
    for key, query in queries.items():
        sig, extra = maps["signals"][key], maps["extra"][key]
        old = dict(zip(sig["ids"] + extra["extra"], sig["logits"] + extra["logits"], strict=True))
        base = maps["baseline"][key]
        row = {"id": key, "query": query, "signal": sig, "wide": maps["wide"][key], "old_scores": old,
               "route": base["route"], "base": base["pages"]["open"], "historical": maps["previous"][key]["pages"]["universal"],
               "field": maps["fields"][key], "weight": blobs["fields"]["weight"]}
        if args.tokens:
            row["token"] = maps["tokens"][key]
            ids, scores = row["token"]["ranked"], row["token"]["scores"]
            if (len(ids) != len(set(ids)) or not set(ids) <= notes.keys() or len(scores) != len(ids)
                    or not all(math.isfinite(s) for s in scores) or any(a < b for a, b in zip(scores, scores[1:]))):
                raise ValueError(f"Invalid MaxSim records for {key}")
        rows.append(row)
    header = {"corpus_sha256": sha(args.corpus), "protocol_sha256": sha(PROTOCOL),
              "inputs_sha256": {name: sha(path) for name, path in paths.items()}}
    return policy, rows, notes, header


def planned(row, policy, with_token):
    return unique(*(cold_candidates(row, arm, policy, token_order(row, arm) if with_token else None)
                    for arm in BLIND_ARMS))


def score_batch(model, pairs):
    encoded = model.tokenizer.encode_batch(pairs)
    feeds = {name: np.asarray([getattr(item, field) for item in encoded], dtype=dtype)
             for name, (field, dtype) in model.inputs.items()}
    result = np.asarray(model.session.run(["logits"], feeds)[0]).reshape(-1)
    if len(result) != len(pairs) or not np.all(np.isfinite(result)):
        raise ValueError("Invalid BGE batch")
    return result


def collect(args):
    policy, rows, notes, header = gather(args)
    sys.path.insert(0, str(ROOT / "apps/backend"))
    from search import prepare_bge, reranking
    if (prepare_bge.MODEL_REVISION != policy["reranker_revision"] or
            not all(prepare_bge.matches_pin(args.model_dir / file, size, pin)
                    for file, (size, pin) in prepare_bge.MODEL_FILES.items())):
        raise ValueError("Missing pinned local pair reader")
    queries = {row["id"]: row["query"] for row in rows}
    desired = {row["id"]: planned(row, policy, args.tokens is not None) for row in rows}
    scores = defaultdict(dict)
    if args.seed:
        seed = read(args.seed)
        comparable = {k: v for k,v in header["inputs_sha256"].items() if k != "tokens"}
        if seed["inputs_sha256"] != comparable or seed["protocol_sha256"] != header["protocol_sha256"]:
            raise ValueError("Wrong initial pair scores")
        seed_rows = keyed(seed["rows"])
        if seed_rows.keys() != queries.keys():
            raise ValueError("Incomplete initial scores")
        for row in rows:
            key = row["id"]
            old = seed_rows[key]["scores"]
            if set(old) != set(planned(row, policy, False)):
                raise ValueError("Initial nominations changed")
            scores[key].update(old)
        header["seed_sha256"] = sha(args.seed)
    tasks = [(key, doc) for key, targets in desired.items() for doc in targets if doc not in scores[key]]
    tasks.sort(key=lambda pair: (len(queries[pair[0]]) + len(notes[pair[1]]), *pair))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    partial = args.out.with_suffix(".partial.jsonl")
    if not partial.exists():
        partial.write_bytes(line(header))
    stored = partial.read_bytes()
    if not stored.endswith(b"\n"):
        stored = stored[:stored.rfind(b"\n") + 1]
        partial.write_bytes(stored)
    records = stored.splitlines()
    if json.loads(records[0]) != header:
        raise ValueError("Checkpoint refers to different input")
    batch_rows = [json.loads(value) for value in records[1:]]
    def apply(batch, index):
        expected = tasks[index * BATCH:(index+1)*BATCH]
        if batch["pairs"] != [list(pair) for pair in expected] or len(batch["logits"]) != len(expected):
            raise ValueError("Unexpected pair batch")
        for (key, doc), score in zip(expected, batch["logits"], strict=True):
            if not math.isfinite(score):
                raise ValueError("Invalid score")
            scores[key][doc] = score
    for i, batch in enumerate(batch_rows):
        apply(batch, i)
    print(f"{len(tasks)} new pairs to score, {len(batch_rows)} batches recorded", flush=True)
    if len(batch_rows)*BATCH < len(tasks):
        model = reranking._BgeReranker(args.model_dir)
        model.scores("tìm tài liệu", ["ghi chú"])
        with partial.open("ab") as out:
            for start in range(len(batch_rows)*BATCH, len(tasks), BATCH):
                block = tasks[start:start+BATCH]
                tick = perf_counter()
                logits = score_batch(model, [(queries[key], notes[doc]) for key, doc in block])
                batch = {"pairs": [list(pair) for pair in block], "logits": [round(float(v), 6) for v in logits],
                         "elapsed_ms": round((perf_counter()-tick)*1000, 3)}
                apply(batch, start//BATCH)
                out.write(line(batch))
                out.flush()
                batch_rows.append(batch)
                if len(batch_rows) % 40 == 0:
                    print(f"{min(start+BATCH,len(tasks))}/{len(tasks)} pairs", flush=True)
    if any(set(scores[key]) != set(docs) for key, docs in desired.items()):
        raise ValueError("Incomplete final score table")
    write(args.out, {**header, "new_pair_count": len(tasks), "batch_size": BATCH,
                     "batch_ms": [row["elapsed_ms"] for row in batch_rows],
                     "rows": [{"id": key, "scores": scores[key]} for key in queries]})


def rank_tail(row, arm, extra_scores, policy):
    base, protected = row["base"], policy["protected"]
    if row["route"] == "one" or arm == "merge_only":
        return unique(base[:protected], row["historical"], base)[:5]
    order = token_order(row, arm)
    choices = cold_candidates(row, arm, policy, order)
    scores = {**row["old_scores"], **{key: extra_scores[key] for key in choices}}
    priors = defaultdict(float)
    for lane in (row["signal"]["app"], row["signal"]["qlvb"], order):
        for i, key in enumerate(lane, 1):
            priors[key] += 1 / math.sqrt(i)
    coverage = row["field"]["coverage"] if arm == "deep_context" and row["weight"] else {}
    value = {key: raw + priors[key] + policy["path_coverage_bonus"] * coverage.get(key, 0.0)
             + policy["retention_bonus"] * (key in base[protected:]) for key, raw in scores.items()}
    return unique(base[:protected], sorted(value, key=lambda key: (-value[key], key)), base[protected:])[:5]


def predict(args):
    policy, rows, notes, header = gather(args)
    raw = read(args.scores)
    if any(raw[k] != header[k] for k in header):
        raise ValueError("Scores do not match the retrieval inputs")
    scored = keyed(raw["rows"])
    if set(scored) != {row["id"] for row in rows}:
        raise ValueError("Incomplete scores")
    output = []
    for row in rows:
        key = row["id"]
        scores = scored[key]["scores"]
        if set(scores) != set(planned(row, policy, True)):
            raise ValueError("Candidate selection changed")
        pages = {name: rank_tail(row, name, scores, policy) for name in ("merge_only", *BLIND_ARMS)}
        if any(page[:3] != row["base"][:3] or len(page) != len(set(page)) or len(page) > 5
               or not set(page) <= notes.keys() for page in pages.values()):
            raise ValueError("Invalid final page")
        output.append({"id": key, "route": row["route"], "pages": pages})
    write(args.out, {**header, "scores_sha256": sha(args.scores), "rows": output})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for name, fn in (("collect", collect), ("predict", predict)):
        cmd = commands.add_parser(name)
        for arg in ("corpus", "signals", "wide", "fields", "baseline", "previous", "extra", "out"):
            cmd.add_argument("--" + arg, required=True, type=Path)
        cmd.add_argument("--tokens", required=name == "predict", type=Path)
        if name == "collect":
            cmd.add_argument("--model-dir", required=True, type=Path)
            cmd.add_argument("--seed", type=Path)
        else:
            cmd.add_argument("--scores", required=True, type=Path)
        cmd.set_defaults(run=fn)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
