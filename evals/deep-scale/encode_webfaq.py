"""Prepare 10k short public Vietnamese answers and 500 corresponding questions for vector retrieval only."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
from urllib.parse import urlsplit

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "evals/vietnamese-journeys/public-1000"
sys.path[:0] = [str(ROOT / "apps/backend"), str(PUBLIC)]
import webfaq_source as source
from search.deep_assets import MODEL_REVISION
from search.deep_encoder import MAX_TOKENS, _load

SIZE = 10_000
QUESTIONS = 500


def select(path):
    """Take one answer per question, cap each host and never include the question in the document."""
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != source.FILE_SHA256:
            raise ValueError("Unexpected WebFAQ v1 Vietnamese snapshot")
    exclude = {json.loads(line)["id"] for line in (PUBLIC / "selection.jsonl").read_bytes().splitlines()}
    candidates = []
    with path.open("rb") as stream:
        for line in stream:
            row = json.loads(line)
            answer = row["answer"]
            if (not 85 <= len(answer) <= 150 or len(row["question"]) > 150
                    or row.get("topic") in source.EXCLUDED_TOPICS or "webfaq-" + row["id"] in exclude):
                continue
            key = source._quality_pair(row["question"], answer)
            if not key:
                continue
            host = source._host(urlsplit(row["origin"]))
            if not host or source._host(urlsplit(row["url"])) != host:
                continue
            order = hashlib.sha256(("deep-scale-v1/" + row["id"]).encode()).digest()
            candidates.append((order, host, key, source._text_key(answer), row["question"], answer))
    seen_questions, seen_answers = set(), set()
    counts = Counter()
    rows = []
    for order, host, key, text, question, answer in sorted(candidates):
        if counts[host] >= 12 or key in seen_questions or text in seen_answers:
            continue
        seen_questions.add(key)
        seen_answers.add(text)
        counts[host] += 1
        rows.append((order, question, answer))
        if len(rows) == SIZE:
            print(f"{SIZE} documents from {len(counts)} hosts", flush=True)
            return rows
    raise ValueError(f"Only {len(rows)} eligible documents")


def encode(model, texts):
    tokens = [model.tokenize(text) for text in texts]
    if max(map(len, tokens)) > MAX_TOKENS:
        raise ValueError("Expected short, untruncated inputs")
    order = sorted(range(len(tokens)), key=lambda i: len(tokens[i]))
    result = np.empty((len(texts), 1024), dtype=np.float32)
    start = perf_counter()
    for offset in range(0, len(order), 16):
        batch = order[offset:offset + 16]
        result[batch], _ = model.encode([tokens[i] for i in batch], project=False)
        if offset % 800 == 0:
            print(f"{offset}/{len(order)} in {perf_counter() - start:.2f} s", flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.out.suffix != ".npz" or args.out.resolve().is_relative_to(ROOT):
        parser.error("Use a new .npz path outside the source tree")
    rows = select(args.source)
    print("Selection digest", hashlib.sha256(b"".join(row[0] for row in rows)).hexdigest(), flush=True)
    model = _load(args.model_dir, None, None)
    if model is None:
        raise RuntimeError("Could not load pinned local BGE-M3 files")
    print("BGE-M3", MODEL_REVISION, flush=True)
    start = perf_counter()
    documents = encode(model, [r[2] for r in rows])
    elapsed = perf_counter() - start
    targets = np.arange(0, SIZE, SIZE // QUESTIONS, dtype=np.int64)
    queries = encode(model, [rows[i][1] for i in targets])
    with args.out.open("xb") as output:
        np.savez(output, documents=documents, queries=queries, targets=targets)
    print(f"Documents {elapsed:.3f}s. Queries and export {perf_counter() - start - elapsed:.3f}s.")


if __name__ == "__main__":
    main()
