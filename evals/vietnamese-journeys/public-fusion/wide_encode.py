"""Encode questions and note windows with pinned BGE-M3 on ONNX Runtime CPU.

Use Python 3.11+ with numpy, onnxruntime and tokenizers. Supply tokenizer.json
from BAAI/bge-m3 at REVISION. For model.safetensors use the equivalent checkpoint
serialization at WEIGHTS_REVISION from BAAI/bge-m3 discussion #130.
To build the runtime bundle,
pass model.safetensors as --checkpoint, onnx/model.onnx from the pinned source
GRAPH_REPOSITORY/GRAPH_REVISION as --template, and a destination as --graph.
Both preparation inputs are verified. The conversion uses the template graph
and replaces its floating-point parameters with the pinned BGE-M3 weights.
For an existing verified runtime bundle, omit --checkpoint and --template.
"""

import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import struct
import sys
from time import perf_counter

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

MODEL = "BAAI/bge-m3"
REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
WEIGHTS_REVISION = "9a0624b896d81da7492a910ffa53731274b6cf3d"
WEIGHTS_SHA256 = "993b2248881724788dcab8c644a91dfd63584b6e5604ff2037cb5541e1e38e7e"
TOKENIZER_SHA256 = "21106b6d7dab2952c1d496fb21d5dc9db75c28ed361a05f5020bbba27810dd08"
GRAPH_REPOSITORY = "AITeamVN/Vietnamese_Embedding_v2"
GRAPH_REVISION = "18b44161e041bf1d3a333ab5144b5b7b93f914d2"
PARAMETER_PREFIX = "0.auto_model."
GRAPH_SHA256 = "8abc48c79bda16d715a7ea838f91b21a97bf22c8f80ad1d11d7701f78ecbad1d"
EXTERNAL_DATA_SHA256 = "79d982f5ee30bbbe3d48ca0ab4597144b69891f19523e34af2ee525fba0fbd06"
EXTERNAL_DATA_SIZE = 2_266_886_160
MAX_TOKENS = 256
MAX_WORDS = 192
MAX_TITLE_WORDS = 32
OVERLAP = 32
WIDTH = 1024


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_varint(data, offset):
    number = shift = 0
    while True:
        byte = data[offset]
        offset += 1
        number |= (byte & 127) << shift
        if byte < 128:
            return number, offset
        shift += 7


def protobuf_fields(data):
    """Read only the scalar, bytes and fixed-size protobuf fields used by this graph."""
    offset = 0
    while offset < len(data):
        tag, offset = read_varint(data, offset)
        field, wire = tag >> 3, tag & 7
        if wire == 0:
            value, offset = read_varint(data, offset)
        else:
            if wire == 2:
                size, offset = read_varint(data, offset)
            else:
                size = {1: 8, 5: 4}[wire]
            value = data[offset:offset + size]
            offset += size
        yield field, value


def field_value(fields, key):
    values = [value for field, value in fields if field == key]
    if len(values) != 1:
        raise ValueError(f"Expected one ONNX protobuf field {key}")
    return values[0]


def tensor_sources(graph):
    """Map ONNX MatMul weights to PyTorch weight names and transpose them on import."""
    weights = {}
    for key, value in graph:
        if key != 1:
            continue
        node = list(protobuf_fields(value))
        if field_value(node, 4) != b"MatMul":
            continue
        inputs = [value.decode() for field, value in node if field == 1]
        if not inputs[1].startswith("onnx::MatMul_"):
            continue
        name = field_value(node, 3).decode()
        match = re.fullmatch(r"/0/auto_model/(encoder/layer\.\d+/.+)/MatMul", name)
        if match is None:
            raise ValueError(f"Cannot map MatMul parameter for {name}")
        parameter = match[1].replace("/", ".") + ".weight"
        if inputs[1] in weights:
            raise ValueError(f"Duplicate MatMul initializer {inputs[1]}")
        weights[inputs[1]] = parameter
    return weights


def copy_range(source, target, offset, length):
    source.seek(offset)
    while length:
        block = source.read(min(length, 16 * 1024**2))
        if not block:
            raise EOFError("Truncated BGE-M3 weights")
        target.write(block)
        length -= len(block)


def materialize_bge(template, checkpoint, graph_path):
    if sha256(template) != GRAPH_SHA256 or sha256(checkpoint) != WEIGHTS_SHA256:
        raise ValueError("Cached ONNX graph or pinned BGE-M3 checkpoint hash does not match")
    model = template.read_bytes()
    graph = list(protobuf_fields(field_value(list(protobuf_fields(model)), 7)))
    transposed = tensor_sources(graph)
    graph_path.parent.mkdir(parents=True, exist_ok=True)
    weight_path = graph_path.with_name("model.onnx_data")
    pending_weights = weight_path.with_suffix(".pending")
    with checkpoint.open("rb") as original, pending_weights.open("wb") as converted:
        header_size = struct.unpack("<Q", original.read(8))[0]
        manifest = json.loads(original.read(header_size))
        expected = set(manifest) - {"__metadata__", "pooler.dense.bias", "pooler.dense.weight"}
        processed = set()
        for key, value in graph:
            if key != 5:
                continue
            initializer = list(protobuf_fields(value))
            name = field_value(initializer, 8).decode()
            parameter = transposed.get(name, name.removeprefix(PARAMETER_PREFIX))
            if parameter not in expected:
                raise ValueError(f"Unexpected ONNX initializer {name}")
            record = manifest[parameter]
            if record["dtype"] != "F32" or field_value(initializer, 2) != 1:
                raise ValueError(f"Expected FP32 at {name}")
            dims = [dim for field, dim in initializer if field == 1]
            external = dict(
                (field_value(entry, 1).decode(), field_value(entry, 2).decode())
                for field, value in initializer if field == 13
                for entry in [list(protobuf_fields(value))]
            )
            start, end = record["data_offsets"]
            length = end - start
            shape = record["shape"]
            if external["location"] != "model.onnx_data" or int(external["length"]) != length:
                raise ValueError(f"Mismatched ONNX parameter storage for {name}")
            transpose = name in transposed
            if dims != (shape[::-1] if transpose else shape):
                raise ValueError(f"Mismatched ONNX parameter dimensions for {name}")
            original_offset = 8 + header_size + start
            converted.seek(int(external["offset"]))
            if transpose:
                original.seek(original_offset)
                value = np.frombuffer(original.read(length), dtype="<f4").reshape(shape)
                converted.write(np.ascontiguousarray(value.T))
            else:
                copy_range(original, converted, original_offset, length)
            processed.add(parameter)
        if processed != expected:
            raise ValueError(f"Incomplete parameter assignment: {sorted(expected - processed)}")
        # The pinned graph stores its zero-filled INT64 token type IDs externally.
        if converted.tell() != 2266820608:
            raise ValueError("Unexpected start of the graph's token type IDs")
        converted.write(bytes(8194 * 8))
    pending_weights.replace(weight_path)
    graph_path.write_bytes(model)
    return graph_path


def progress(message):
    print(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {message}", flush=True)


def peak_rss_bytes():
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (field, ctypes.c_size_t) for field in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
                    "PagefileUsage", "PeakPagefileUsage",
                )
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        library = ctypes.WinDLL("psapi", use_last_error=True)
        library.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD]
        if not library.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return counters.PeakWorkingSetSize

    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if platform.system() == "Darwin" else peak * 1024


class Encoder:
    def __init__(self, graph, tokenizer, threads):
        self.tokenizer = Tokenizer.from_file(str(tokenizer))
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.session = ort.InferenceSession(str(graph), sess_options=options, providers=["CPUExecutionProvider"])
        self.inputs = [item.name for item in self.session.get_inputs()]
        self.output = "token_embeddings"
        if self.output not in {item.name for item in self.session.get_outputs()}:
            raise ValueError("Expected XLM-R token_embeddings")

    def tokenize(self, text):
        return self.tokenizer.encode(text).ids

    def encode(self, rows):
        length = max(map(len, rows))
        ids = np.full((len(rows), length), 1, dtype=np.int64)
        attention = np.zeros_like(ids)
        for index, row in enumerate(rows):
            ids[index, :len(row)] = row
            attention[index, :len(row)] = 1
        feeds = {"input_ids": ids, "attention_mask": attention}
        if "token_type_ids" in self.inputs:
            feeds["token_type_ids"] = np.zeros_like(ids)
        values = self.session.run([self.output], feeds)[0][:, 0, :]
        if values.shape != (len(rows), WIDTH) or values.dtype != np.float32:
            raise ValueError("Unexpected BGE-M3 output shape or precision")
        norms = np.linalg.norm(values.astype(np.float64), axis=1, keepdims=True)
        if not np.isfinite(norms).all() or np.any(norms == 0):
            raise ValueError("Invalid BGE-M3 norm")
        return (values / norms).astype(np.float32)

    def query_tokens(self, query):
        ids = self.tokenize(query)
        return ids[:MAX_TOKENS - 1] + ids[-1:] if len(ids) > MAX_TOKENS else ids

    def windows(self, document):
        title = (document.get("title") or "").strip()
        heading = " ".join(title.split()[:MAX_TITLE_WORDS])
        body = "\n".join(document.get(key) or "" for key in ("description", "note"))
        words = body.split()
        if not words:
            yield self.query_tokens(title)
            return
        offset = 0
        while offset < len(words):
            stop = min(offset + MAX_WORDS, len(words))
            while True:
                passage = " ".join(words[offset:stop])
                ids = self.tokenize(f"{heading}\n{passage}" if heading else passage)
                if len(ids) <= MAX_TOKENS or stop == offset + 1:
                    break
                # Shrink the word span to the subword budget before choosing the next overlap.
                estimate = (stop - offset) * MAX_TOKENS // len(ids)
                stop = offset + max(1, min(stop - offset - 1, estimate))
            if len(ids) > MAX_TOKENS:
                ids = ids[:MAX_TOKENS - 1] + ids[-1:]
            yield ids
            if stop == len(words):
                return
            offset = max(offset + 1, stop - OVERLAP)


def encode_rows(encoder, rows, batch_size, cache, label):
    start = perf_counter()
    missing = list(dict.fromkeys(row for row in rows if row not in cache))
    # Similar sequence lengths keep attention padding small.
    missing.sort(key=len)
    progress(f"{label}: {len(rows)} rows, {len(missing)} unique uncached, batch {batch_size}")
    for offset in range(0, len(missing), batch_size):
        batch = missing[offset:offset + batch_size]
        values = encoder.encode(batch)
        cache.update(zip(batch, values))
        done = offset + len(batch)
        if done % (batch_size * 10) == 0 or done == len(missing):
            progress(f"{label}: {done}/{len(missing)} uncached encoded in {perf_counter() - start:.1f} s")
    vectors = np.stack([cache[row] for row in rows])
    return vectors, perf_counter() - start, len(missing)


def single_query_timings(encoder, queries, count):
    indices = np.linspace(0, len(queries) - 1, min(len(queries), count), dtype=int)
    encoder.encode([encoder.query_tokens(queries[indices[0]])])
    elapsed = []
    for index in indices:
        start = perf_counter()
        encoder.encode([encoder.query_tokens(queries[index])])
        elapsed.append((perf_counter() - start) * 1000)
    return {"queries": len(elapsed), "p50_ms": float(np.percentile(elapsed, 50)),
            "p95_ms": float(np.percentile(elapsed, 95))}


def encode_corpus(path, output, encoder, args, run, cache):
    corpus_bytes = path.read_bytes()
    data = json.loads(corpus_bytes.decode("utf-8-sig"))
    docs = data["items"]
    cases = data["cases"]
    doc_ids = [str(doc["id"]) for doc in docs]
    case_ids = [str(case["id"]) for case in cases]
    if not doc_ids or not case_ids or len(set(doc_ids)) != len(doc_ids) or len(set(case_ids)) != len(case_ids):
        raise ValueError(f"Empty corpus or duplicate input IDs: {path}")
    queries = [case["query"].strip() for case in cases]
    label = str(len(cases))
    start = perf_counter()
    chunk_rows = []
    chunk_doc_indices = []
    for index, doc in enumerate(docs):
        for ids in encoder.windows(doc):
            chunk_rows.append(tuple(ids))
            chunk_doc_indices.append(index)
    chunk_vectors, chunk_seconds, chunk_inferences = encode_rows(encoder, chunk_rows, args.batch_size, cache,
                                                                  f"{label} chunks")
    index_seconds = perf_counter() - start
    start = perf_counter()
    query_rows = [tuple(encoder.query_tokens(query)) for query in queries]
    query_vectors, query_seconds, query_inferences = encode_rows(encoder, query_rows, args.batch_size, cache,
                                                                  f"{label} queries")
    query_total_seconds = perf_counter() - start
    chunk_indices = np.asarray(chunk_doc_indices, dtype=np.int32)
    output.mkdir(parents=True, exist_ok=True)
    result = output / f"vectors-{label}.npz"
    pending = result.with_suffix(".pending")
    with pending.open("wb") as stream:
        np.savez(stream, query_vectors=query_vectors, chunk_vectors=chunk_vectors, chunk_doc_indices=chunk_indices,
                 doc_ids=np.asarray(doc_ids), case_ids=np.asarray(case_ids))
    pending.replace(result)
    progress(f"{label}: wrote {result}")
    timing = single_query_timings(encoder, queries, args.latency_samples)
    stats = {**run, "corpus_sha256": hashlib.sha256(corpus_bytes).hexdigest(), "array_sha256": sha256(result),
             "cases": len(case_ids), "documents": len(doc_ids), "chunks": len(chunk_rows),
             "index_seconds": index_seconds, "chunk_inference_seconds": chunk_seconds,
             "chunk_unique_inferences": chunk_inferences, "query_seconds": query_total_seconds,
             "query_inference_seconds": query_seconds, "query_unique_inferences": query_inferences,
             "single_query_warm": timing, "process_peak_rss_bytes": peak_rss_bytes()}
    receipt = result.with_suffix(".json")
    pending_receipt = receipt.with_suffix(".json.pending")
    pending_receipt.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    pending_receipt.replace(receipt)
    progress(f"{label}: wrote {receipt}")


def main():
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", action="append", type=Path, required=True)
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, help="Pinned BGE-M3 model.safetensors to convert")
    parser.add_argument("--template", type=Path, help="Pinned ONNX topology to use with --checkpoint")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--latency-samples", type=int, default=40)
    args = parser.parse_args()
    if min(args.threads, args.batch_size, args.latency_samples) < 1:
        parser.error("threads, batch size and latency samples must be positive")
    if bool(args.checkpoint) != bool(args.template):
        parser.error("--checkpoint and --template must be supplied together")
    if args.checkpoint:
        progress(f"PID {os.getpid()}: converting pinned model checkpoint")
        materialize_bge(args.template, args.checkpoint, args.graph)
    progress(f"PID {os.getpid()}: verifying model artifacts")
    if sha256(args.tokenizer) != TOKENIZER_SHA256 or sha256(args.graph) != GRAPH_SHA256:
        raise ValueError("Tokenizer or graph differs from the pinned artifacts")
    external = args.graph.with_name("model.onnx_data")
    if external.stat().st_size != EXTERNAL_DATA_SIZE or sha256(external) != EXTERNAL_DATA_SHA256:
        raise ValueError("External weights differ from the pinned BGE-M3 conversion")
    progress("loading CPU model")
    start = perf_counter()
    encoder = Encoder(args.graph, args.tokenizer, args.threads)
    load_seconds = perf_counter() - start
    encoder.encode([encoder.query_tokens("tìm tài liệu")])
    progress(f"model loaded and warmed, load {load_seconds:.3f} s")
    run = {"model": MODEL, "revision": REVISION, "checkpoint_revision": WEIGHTS_REVISION,
           "checkpoint_sha256": WEIGHTS_SHA256,
           "graph_sha256": GRAPH_SHA256, "graph_repository": GRAPH_REPOSITORY, "graph_revision": GRAPH_REVISION,
           "external_data_sha256": EXTERNAL_DATA_SHA256,
           "tokenizer_sha256": TOKENIZER_SHA256, "provider": encoder.session.get_providers(),
           "precision": "float32", "pooling": "CLS then L2 normalize", "threads": args.threads,
           "batch_size": args.batch_size, "word_window": MAX_WORDS, "word_overlap": OVERLAP,
           "max_tokens": MAX_TOKENS, "title_prefix_words": MAX_TITLE_WORDS,
           "session_load_seconds": load_seconds, "os": platform.platform(),
           "cpu": platform.processor(), "logical_cpus": os.cpu_count(),
           "versions": {package: version(package) for package in ("numpy", "onnxruntime", "tokenizers")}}
    # A cache hit requires identical token IDs in this same encoder session.
    cache = {}
    for corpus in args.corpus:
        encode_corpus(corpus, args.out_dir, encoder, args, run, cache)


if __name__ == "__main__":
    main()
