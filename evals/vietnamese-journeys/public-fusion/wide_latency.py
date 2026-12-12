"""Measure warm single-request CPU latency after the wide policy is frozen."""

import argparse
from collections import Counter
from functools import partial
from hashlib import sha256
from importlib.metadata import version
from math import ceil
import os
from pathlib import Path
import platform
from statistics import mean, median
import sys
from time import perf_counter

from encode_pool import ROOT, keyed, read, sha
from replay import RELEASES, write


SEED = "public-fusion-wide-latency-1"
WARMUP = "tìm tài liệu hướng dẫn"
ROUTES = ("one", "verify", "withheld")
SAMPLE_SIZE = 40


def sample_queries(queries, size):
    if not 1 <= size <= len(queries):
        raise ValueError(f"Sample size must be between 1 and {len(queries)}")
    ordered = sorted(queries, key=lambda key: (sha256(f"{SEED}:{key}".encode()).digest(), key))
    return [(key, queries[key]) for key in ordered[:size]]


def distribution(samples):
    values = sorted(samples)
    if not values:
        return {"n": 0, "mean": None, "p50": None, "p95": None, "max": None}
    return {"n": len(values), "mean": round(mean(values), 3),
            "p50": round(median(values), 3), "p95": round(values[ceil(.95 * len(values)) - 1], 3),
            "max": round(values[-1], 3)}


def expand_request(row, signal, policy, query, passages, reranker, new_candidates, apply_extra, terms):
    start = perf_counter()
    ids = new_candidates(row, signal, policy)
    texts = [passages[doc] for doc in ids]
    nominated = perf_counter()
    logits = reranker.scores(query, texts) if texts else ()
    scored = perf_counter()
    decision = apply_extra(row, signal, policy, ids, [round(score, 6) for score in logits], terms, query)
    finished = perf_counter()
    return ids, decision["route"], finished, {
        "extra_nomination": (nominated - start) * 1000,
        "extra_cross_encoder": (scored - nominated) * 1000 if texts else 0.0,
        "extra_selection": (finished - scored) * 1000,
    }


def run_request(key, query, encoder, index, policy, fast_decision, select, signals, passages, reranker, expand=None):
    start = perf_counter()
    vector = encoder.encode([encoder.query_tokens(query)])[0]
    encoded = perf_counter()
    row = index.lookup(query, vector)
    looked_up = perf_counter()
    _, shortcut, _ = fast_decision(row, policy)
    fast_ready = perf_counter()
    timing = {"query_encode": (encoded - start) * 1000, "wide_lookup": (looked_up - encoded) * 1000,
              "fast_rank_and_gate": (fast_ready - looked_up) * 1000, "fast_only": (fast_ready - start) * 1000}
    route = "one"
    pairs = 0
    if not shortcut:
        stored = signals[key]
        candidates = [passages[doc] for doc in stored["ids"]]
        pairs = len(candidates)
        candidates_ready = perf_counter()
        # Match the prior scorer's precision and use only the freshly computed logits.
        logits = reranker.scores(query, candidates) if candidates else ()
        verified = perf_counter()
        signal = {**stored, "logits": [round(score, 6) for score in logits]}
        route = select(row, signal, policy)["route"]
        finished = perf_counter()
        if route not in ("verify", "withheld"):
            raise ValueError(f"Deferred gate disagrees with final route for {key}: {route}")
        timing.update(legacy_pool=(candidates_ready - fast_ready) * 1000,
                      cross_encoder=(verified - candidates_ready) * 1000,
                      cascade_selection=(finished - verified) * 1000)
    else:
        finished = fast_ready
    timing["cascade_wall"] = (finished - start) * 1000
    result = {"id": key, "route": route, "reranker_pairs": pairs, "ms": timing}
    if expand is not None:
        ids, expanded_route, expanded_finished, extra_timing = [], route, finished, {}
        if not shortcut:
            ids, expanded_route, expanded_finished, extra_timing = expand(row, signal, policy, query)
            timing.update(extra_timing)
            if not ids:
                # The independent nomination ran, but there was no extra model batch.
                del timing["extra_cross_encoder"]
        timing["expanded_wall"] = (expanded_finished - start) * 1000
        result.update(extra_candidate_ids=ids, expanded_route=expanded_route)
    return result


def summarize(rows):
    routes = Counter(row["route"] for row in rows)
    deferred = [row for row in rows if row["route"] != "one"]
    stages = dict.fromkeys(key for row in rows for key in row["ms"])
    summary = {
        "route_counts": {route: routes[route] for route in ROUTES},
        "deferred_rate": len(deferred) / len(rows),
        "cross_encoder_calls": sum(row["reranker_pairs"] > 0 for row in deferred),
        "reranker_pairs_total": sum(row["reranker_pairs"] for row in rows),
        "reranker_pairs_when_deferred": distribution([row["reranker_pairs"] for row in deferred]),
        "ms": {stage: distribution([row["ms"][stage] for row in rows if stage in row["ms"]]) for stage in stages},
        "cascade_wall_by_route_ms": {
            route: distribution([row["ms"]["cascade_wall"] for row in rows if row["route"] == route])
            for route in ROUTES
        },
        "cascade_wall_when_deferred_ms": distribution([row["ms"]["cascade_wall"] for row in deferred]),
    }
    if "expanded_wall" in stages:
        extra_counts = [len(row["extra_candidate_ids"]) for row in rows]
        summary["expansion"] = {
            "route_counts": dict(Counter(row["expanded_route"] for row in rows)),
            "extra_cross_encoder_calls": sum(count > 0 for count in extra_counts),
            "extra_pairs_total": sum(extra_counts),
            "extra_pairs_per_batch": distribution([count for count in extra_counts if count > 0]),
            "expanded_wall_when_deferred_ms": distribution([row["ms"]["expanded_wall"] for row in deferred]),
        }
    return summary


def cpu_identity():
    if os.name == "nt":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    return platform.processor()


def model_directory(explicit, prepare_bge):
    if explicit is not None:
        locations = [explicit]
    else:
        locations = [prepare_bge.model_directory()]
        if local_app_data := os.getenv("LOCALAPPDATA"):
            locations.append(Path(local_app_data) / "Temp/ktt-rc25-qa/semantic-120-models/reranker")
    for directory in locations:
        if directory and all(prepare_bge.matches_pin(directory / name, size, digest)
                             for name, (size, digest) in prepare_bge.MODEL_FILES.items()):
            return directory
    raise ValueError("Pinned reranker files unavailable. Pass --reranker-model-dir with a prepared local directory")


def execute(args):
    import numpy as np

    from wide_encode import Encoder, REVISION, peak_rss_bytes
    from passage_scores import implementation
    from wide_policy import FILES, fast_decision, select
    from wide_search import WideIndex

    sys.path.insert(0, str(ROOT / "apps/backend"))
    from search import prepare_bge, reranking

    corpus = read(args.corpus)
    corpus_hash = sha(args.corpus)
    policy_hash = sha(args.policy)
    if policy_hash != args.policy_sha256:
        raise ValueError("The supplied policy does not match the frozen policy hash")
    policy = read(args.policy)
    if policy["code_sha256"] != implementation(*FILES):
        raise ValueError("Policy was frozen with different ranking or routing code")
    items = corpus["items"]
    query_rows = keyed(corpus["cases"])
    if len(query_rows) != 1000 or RELEASES.get(corpus["version"]) != corpus_hash:
        raise ValueError("Expected the frozen 1,000-question public corpus")
    queries = {key: row["query"].strip() for key, row in query_rows.items()}
    sampled = sample_queries(queries, args.sample_size)

    signal_hash = sha(args.signals)
    official = read(args.signals)
    rows = keyed(official["cases"])
    published = read(Path(__file__).with_name("summary-1000.json"))
    if (signal_hash != published["signals_sha256"] or official["corpus_sha256"] != corpus_hash or
            rows.keys() != query_rows.keys() or
            official["bge_model_revision"] != prepare_bge.MODEL_REVISION):
        raise ValueError("Legacy retrieval receipt differs from the frozen corpus or reranker revision")
    # Project the historical candidate inputs up front. No historical logits enter the timed request.
    signal_fields = ("ids", "app", "qlvb", "text_cover")
    signals = {key: {field: row[field] for field in signal_fields} for key, row in rows.items()}
    passages = {item["id"]: "\n".join(item[field] for field in ("title", "description", "note")
                                      if item.get(field))[:reranking.MAX_PASSAGE_CHARS] for item in items}
    for signal in signals.values():
        expected = list(dict.fromkeys(signal["qlvb"][:8] + signal["app"][:3]))
        if (signal["ids"] != expected or not set(expected) <= passages.keys() or
                len(expected) != len(signal["text_cover"])):
            raise ValueError("Invalid legacy reranker candidate IDs")

    vector_stats = read(args.vectors.with_suffix(".json"))
    vector_hash = sha(args.vectors)
    if (vector_stats["corpus_sha256"] != corpus_hash or vector_stats["array_sha256"] != vector_hash or
            vector_stats["revision"] != REVISION):
        raise ValueError("Expected pinned BGE-M3 vectors for the 1,000-question corpus")
    model_hashes = {"graph_sha256": sha(args.graph), "tokenizer_sha256": sha(args.tokenizer),
                    "external_data_sha256": sha(args.graph.with_name("model.onnx_data"))}
    if any(vector_stats[key] != digest for key, digest in model_hashes.items()):
        raise ValueError("Live BGE-M3 files differ from those used to encode the index")

    with np.load(args.vectors, allow_pickle=False) as arrays:
        if (arrays["doc_ids"].tolist() != list(passages) or
                arrays["case_ids"].tolist() != list(query_rows)):
            raise ValueError("Vector IDs are out of order for the frozen corpus")
        started = perf_counter()
        index = WideIndex(items, arrays["chunk_vectors"], arrays["chunk_doc_indices"])
        index_load_ms = (perf_counter() - started) * 1000
    reranker_dir = model_directory(args.reranker_model_dir, prepare_bge)
    started = perf_counter()
    encoder = Encoder(args.graph, args.tokenizer, args.threads)
    reranker = reranking._BgeReranker(reranker_dir)
    session_load_ms = (perf_counter() - started) * 1000

    expand = None
    extra_rows = {}
    if args.extra_candidates:
        from terms import IndexTerms
        from wide_expand import PROTOCOL, apply_extra, new_candidates

        extra_receipt = read(args.extra_candidates)
        extra_rows = keyed(extra_receipt["rows"])
        expected = {"corpus_sha256": corpus_hash, "policy_sha256": policy_hash, "protocol_sha256": sha(PROTOCOL),
                    "signals_sha256": signal_hash, "implementation_sha256": implementation("wide_expand.py")}
        if any(extra_receipt.get(key) != value for key, value in expected.items()) or extra_rows.keys() != query_rows.keys():
            raise ValueError("Extra candidate receipt does not cover the frozen corpus and policy")
        expand = partial(expand_request, passages=passages, reranker=reranker, new_candidates=new_candidates,
                         apply_extra=apply_extra, terms=IndexTerms(items))

    for _ in range(3):
        vector = encoder.encode([encoder.query_tokens(WARMUP)])[0]
        fast_decision(index.lookup(WARMUP, vector), policy)
        reranker.scores(WARMUP, ["Đây là văn bản dùng để làm nóng mô hình."])

    started = perf_counter()
    timed = [run_request(key, query, encoder, index, policy, fast_decision, select, signals, passages, reranker, expand)
             for key, query in sampled]
    wall_seconds = perf_counter() - started
    if expand is not None:
        for row in timed:
            if row["extra_candidate_ids"] != extra_rows[row["id"]]["extra"]:
                raise ValueError(f"Live extra candidate IDs disagree with the frozen receipt for {row['id']}")
    summary = summarize(timed)
    summary.update(sample_loop_wall_ms=round(wall_seconds * 1000, 3),
                   sample_loop_requests_per_second=round(len(timed) / wall_seconds, 3),
                   sample_loop_scope="expanded" if expand is not None else "cascade",
                   cascade_compute_requests_per_second=round(1000 / mean(row["ms"]["cascade_wall"] for row in timed), 3),
                   fast_only_compute_requests_per_second=round(1000 / mean(row["ms"]["fast_only"] for row in timed), 3))
    return {"schema": "wide-source-warm-cpu-latency-1", "corpus_sha256": corpus_hash,
            "input_sha256": {"vectors": vector_hash, "vector_receipt": sha(args.vectors.with_suffix(".json")),
                             "legacy_signals": signal_hash, "policy": policy_hash,
                             **({"extra_candidates": sha(args.extra_candidates),
                                 "wide_expand.py": sha(Path(__file__).with_name("wide_expand.py"))}
                                if expand is not None else {}),
                             **{name: sha(Path(__file__).with_name(name)) for name in (
                                 "wide_latency.py", "wide_encode.py", "wide_search.py", "wide_policy.py",
                                 "replay.py", "passage_index.py", "terms.py")}},
            "settings": {"bank_size": len(queries), "sample_seed": SEED, "sample_size": len(timed),
                         "sample_order": "ascending SHA-256 of seed:case_id", "warmups_per_model": 3,
                         "p95_method": "nearest rank", "fast_only_timing": "request prefix through fast gate",
                         "concurrent_requests": 1, "paid_api_calls": 0,
                         "extra_profile": expand is not None,
                         "documents": len(items), "document_chunks": len(index.vectors),
                         "encoder_batch": 1, "encoder_threads": args.threads, "reranker_threads": 4,
                         "reranker_max_tokens": reranking.MAX_TOKENS, "reranker_max_passage_chars": reranking.MAX_PASSAGE_CHARS,
                         "note": "Warm local CPU compute with offline document vectors, live BM25, and recorded legacy candidate retrieval. Excludes PostgreSQL, live app/QLVB retrieval, network, and UI."},
            "runtime": {"cpu": cpu_identity(), "logical_cpus": os.cpu_count(), "os": platform.platform(),
                        "python": platform.python_version(), "peak_rss_bytes": peak_rss_bytes(),
                        "package_versions": {package: version(package) for package in ("numpy", "onnxruntime", "tokenizers")},
                        "encoder_revision": REVISION, "encoder_files": model_hashes,
                        "encoder_provider": encoder.session.get_providers(),
                        "reranker_revision": prepare_bge.MODEL_REVISION,
                        "reranker_provider": reranker.session.get_providers(),
                        "index_load_and_bm25_build_ms": round(index_load_ms, 3),
                        "session_load_ms": round(session_load_ms, 3)},
            "summary": summary, "rows": timed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "vectors", "signals", "policy", "graph", "tokenizer", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--policy-sha256", required=True, type=str.lower)
    parser.add_argument("--reranker-model-dir", type=Path)
    parser.add_argument("--extra-candidates", type=Path, help="Validate independently selected extra batches against this frozen receipt")
    parser.add_argument("--sample-size", type=int, default=SAMPLE_SIZE)
    parser.add_argument("--threads", type=int, default=6)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("--threads must be positive")
    result = execute(args)
    write(args.out, result)
    print(result["summary"], flush=True)


if __name__ == "__main__":
    main()
