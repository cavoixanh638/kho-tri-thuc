"""Rank a fixed, label-blind candidate union with BGE-M3 ColBERT MaxSim."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

import numpy as np

from wide_encode import (
    EXTERNAL_DATA_SHA256, EXTERNAL_DATA_SIZE, GRAPH_SHA256, MAX_TOKENS, MAX_WORDS,
    MODEL, OVERLAP, REVISION, TOKENIZER_SHA256, WIDTH, Encoder, peak_rss_bytes, progress, sha256,
)


PROJECTION_SHA256 = "19bfbae397c2b7524158c919d0e9b19393c5639d098f0a66932c91ed8f5f9abb"
DEPTH = 25


def load_projection(path):
    """Read the two pinned contiguous tensors without deserializing pickle."""
    if sha256(path) != PROJECTION_SHA256:
        raise ValueError("ColBERT projection differs from the official BAAI/bge-m3 revision")
    with ZipFile(path) as archive:
        if archive.read("colbert_linear/byteorder") != b"little":
            raise ValueError("Unexpected byte order for the pinned projection")
        weight = np.frombuffer(archive.read("colbert_linear/data/0"), dtype="<f2").reshape(WIDTH, WIDTH)
        bias = np.frombuffer(archive.read("colbert_linear/data/1"), dtype="<f2").reshape(WIDTH)
    return np.ascontiguousarray(weight.T, dtype=np.float32), bias.astype(np.float32)


class TokenEncoder(Encoder):
    def __init__(self, graph, tokenizer, threads, projection):
        super().__init__(graph, tokenizer, threads)
        self.weight, self.bias = projection

    def encode(self, rows):
        length = max(map(len, rows))
        ids = np.full((len(rows), length), 1, dtype=np.int64)
        attention = np.zeros_like(ids)
        for index, row in enumerate(rows):
            ids[index, :len(row)] = row
            attention[index, :len(row)] = 1
        inputs = {"input_ids": ids, "attention_mask": attention}
        if "token_type_ids" in self.inputs:
            inputs["token_type_ids"] = np.zeros_like(ids)
        hidden = self.session.run([self.output], inputs)[0]
        if hidden.shape != (len(rows), length, WIDTH) or hidden.dtype != np.float32:
            raise ValueError("Unexpected BGE-M3 hidden states")
        # The published inference API removes CLS and right padding. EOS participates.
        unpadded = np.concatenate([hidden[index, 1:len(row)] for index, row in enumerate(rows)])
        projected = unpadded @ self.weight + self.bias
        norms = np.linalg.norm(projected, axis=1, keepdims=True)
        if not np.isfinite(norms).all() or np.any(norms == 0):
            raise ValueError("Invalid projected token norms")
        return projected / norms


def encode_index(encoder, rows, batch_size, path, label):
    lengths = np.asarray([len(row) - 1 for row in rows], dtype=np.int64)
    if not len(lengths) or np.any(lengths < 1):
        raise ValueError(f"Empty projected-token input: {label}")
    offsets = np.concatenate(([0], np.cumsum(lengths)))
    values = np.memmap(path, mode="w+", dtype=np.float32, shape=(int(offsets[-1]), WIDTH))
    order = np.argsort(lengths, kind="stable")
    start = perf_counter()
    for offset in range(0, len(order), batch_size):
        batch = order[offset:offset + batch_size]
        projected = encoder.encode([rows[i] for i in batch])
        cursor = 0
        for index in batch:
            count = lengths[index]
            values[offsets[index]:offsets[index + 1]] = projected[cursor:cursor + count]
            cursor += count
        done = offset + len(batch)
        if done == len(order) or done % (batch_size * 10) == 0:
            progress(f"{label}: {done}/{len(order)} encoded in {perf_counter() - start:.1f} s")
    values.flush()
    return values, offsets, perf_counter() - start


def read_ranks(path, digest, rows_key, expected_ids):
    payload = path.read_bytes()
    data = json.loads(payload.decode("utf-8-sig"))
    if data["corpus_sha256"] != digest:
        raise ValueError(f"Unexpected ranking input corpus: {path}")
    raw = data[rows_key]
    rows = {row["id"]: row for row in raw}
    if len(rows) != len(raw) or rows.keys() != expected_ids:
        raise ValueError(f"Ranking input ID mismatch: {path}")
    return rows, hashlib.sha256(payload).hexdigest()


def candidate_union(args, digest, query_ids, doc_ids):
    sources = {}
    hashes = {}
    for name in ("signals", "wide", "fields", "expert", "expanded"):
        rows_key = "cases" if name == "signals" else "rows"
        sources[name], hashes[name] = read_ranks(getattr(args, name), digest, rows_key, set(query_ids))
    candidates = {}
    available = set(doc_ids)
    for key in query_ids:
        signal, wide, field, expert, expanded = (table[key] for table in sources.values())
        lanes = (signal["qlvb"][:DEPTH], signal["app"][:DEPTH], wide["dense"][:DEPTH], wide["sparse"][:DEPTH],
                 field["ranked"][:DEPTH], field["body"][:DEPTH], field["path_only"][:5],
                 expert["previous"][:5], expert["universal"][:5], expanded["pages"]["open"][:5])
        pool = list(dict.fromkeys(doc for lane in lanes for doc in lane))
        if not set(pool) <= available:
            raise ValueError(f"Unknown indexed document in candidate input: {key}")
        candidates[key] = pool
    return candidates, hashes


def score_candidates(query, passages, offsets, chunk_ranges):
    """Average token MaxSim per window, then take the maximum window score per note."""
    if not chunk_ranges:
        return np.empty(0, dtype=np.float32)
    chunk_indices = np.fromiter((index for first, last in chunk_ranges for index in range(first, last)),
                                dtype=np.int64)
    starts, ends = offsets[chunk_indices], offsets[chunk_indices + 1]
    segments = np.concatenate(([0], np.cumsum(ends - starts)))
    joined = np.concatenate([passages[start:end] for start, end in zip(starts, ends, strict=True)])
    similarities = query @ joined.T
    best_per_token = np.maximum.reduceat(similarities, segments[:-1], axis=1)
    chunk_scores = best_per_token.mean(axis=0, dtype=np.float64)
    note_segments = np.concatenate(([0], np.cumsum([last - first for first, last in chunk_ranges])))
    return np.maximum.reduceat(chunk_scores, note_segments[:-1])


def run(args):
    corpus = args.corpus.read_bytes()
    digest = hashlib.sha256(corpus).hexdigest()
    data = json.loads(corpus.decode("utf-8-sig"))
    items = data["items"]
    queries = [(row["id"], row["query"].strip()) for row in data["cases"]]
    del data, corpus
    doc_ids = [row["id"] for row in items]
    query_ids = [key for key, _ in queries]
    if len(set(doc_ids)) != len(doc_ids) or len(set(query_ids)) != len(query_ids):
        raise ValueError("Duplicate document or query ID")
    candidates, input_hashes = candidate_union(args, digest, query_ids, doc_ids)
    progress(f"{len(queries)} questions: verified candidate union totaling {sum(map(len, candidates.values()))} pairs")
    if sha256(args.graph) != GRAPH_SHA256 or sha256(args.tokenizer) != TOKENIZER_SHA256:
        raise ValueError("Unexpected tokenizer or ONNX graph")
    external = args.graph.with_name("model.onnx_data")
    if external.stat().st_size != EXTERNAL_DATA_SIZE or sha256(external) != EXTERNAL_DATA_SHA256:
        raise ValueError("Unexpected ONNX external weights")

    started = perf_counter()
    encoder = TokenEncoder(args.graph, args.tokenizer, args.threads, load_projection(args.projection))
    load_seconds = perf_counter() - started
    progress(f"loaded pinned BGE-M3 and official ColBERT projection in {load_seconds:.1f} s")
    chunks = []
    ranges = {}
    for item in items:
        first = len(chunks)
        chunks.extend(encoder.windows(item))
        ranges[item["id"]] = first, len(chunks)
    query_inputs = [encoder.query_tokens(query) for _, query in queries]

    with TemporaryDirectory(prefix="kt-colbert-") as scratch:
        doc, doc_offsets, doc_seconds = encode_index(encoder, chunks, args.batch_size,
                                                     Path(scratch) / "doc.f32", "document windows")
        qry, query_offsets, query_seconds = encode_index(encoder, query_inputs, args.batch_size,
                                                        Path(scratch) / "query.f32", "questions")
        del encoder
        rows = []
        per_query_ms = []
        start = perf_counter()
        for index, key in enumerate(query_ids):
            pool = candidates[key]
            t0 = perf_counter()
            scores = score_candidates(qry[query_offsets[index]:query_offsets[index + 1]], doc, doc_offsets,
                                      [ranges[doc_id] for doc_id in pool])
            ranking = sorted(zip(pool, scores, strict=True), key=lambda pair: (-pair[1], pair[0]))
            rows.append({"id": key, "ranked": [doc_id for doc_id, _ in ranking],
                         "scores": [float(score) for _, score in ranking]})
            per_query_ms.append((perf_counter() - t0) * 1000)
            if (index + 1) % 100 == 0:
                progress(f"MaxSim: {index + 1}/{len(query_ids)} ranked in {perf_counter() - start:.1f} s")
        match_seconds = perf_counter() - start
        del doc, qry

    quality = {"model": MODEL, "revision": REVISION, "projection_sha256": PROJECTION_SHA256,
               "graph_sha256": GRAPH_SHA256, "external_data_sha256": EXTERNAL_DATA_SHA256,
               "tokenizer_sha256": TOKENIZER_SHA256, "precision": "float32 with official FP16 projection weights",
               "pooling": "mean of MaxSim for each non-CLS, non-padding query token; max over document windows",
               "window_words": MAX_WORDS, "window_overlap_words": OVERLAP, "max_tokens": MAX_TOKENS,
               "queries": len(query_ids), "documents": len(doc_ids), "windows": len(chunks),
               "query_tokens": int(query_offsets[-1]), "window_tokens": int(doc_offsets[-1]),
               "candidate_pairs": sum(map(len, candidates.values())), "threads": args.threads,
               "batch_size": args.batch_size, "model_load_seconds": load_seconds, "document_seconds": doc_seconds,
               "query_seconds": query_seconds, "maxsim_seconds": match_seconds,
               "maxsim_p50_ms": float(np.percentile(per_query_ms, 50)),
               "maxsim_p95_ms": float(np.percentile(per_query_ms, 95)), "peak_rss_bytes": peak_rss_bytes()}
    out = {"corpus_sha256": digest, "input_sha256": input_hashes, "stats": quality, "rows": rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pending = args.out.with_suffix(".json.pending")
    pending.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n",
                       encoding="utf-8", newline="\n")
    pending.replace(args.out)
    progress(f"wrote {args.out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "signals", "wide", "fields", "expert", "expanded", "graph", "tokenizer", "projection", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()
    if min(args.threads, args.batch_size) < 1:
        parser.error("threads and batch size must be positive")
    run(args)


if __name__ == "__main__":
    main()
