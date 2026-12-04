"""Collect model and BM25 matches over the entire supplied library, without answer keys."""

import argparse
from pathlib import Path

import numpy as np

from encode_pool import read, sha
from passage_index import PassageIndex
from replay import RELEASES, write


DEPTH = 25
WEIGHTS = ((1, 0), (2, 1), (1, 1), (1, 2), (0, 1))
RRF_K = 12


class WideIndex:
    def __init__(self, items, vectors, chunk_doc_indices):
        self.ids = [item["id"] for item in items]
        self.vectors = np.asarray(vectors, dtype=np.float32)
        owners = np.asarray(chunk_doc_indices)
        if (self.vectors.ndim != 2 or self.vectors.shape[1] != 1024 or
                owners.ndim != 1 or len(owners) != len(self.vectors) or not len(owners) or
                owners[0] != 0 or owners[-1] != len(items) - 1 or
                not np.all(np.isin(np.diff(owners), [0, 1])) or len(set(self.ids)) != len(items)):
            raise ValueError("Expected contiguous, ordered chunks for every indexed note")
        self.starts = np.r_[0, 1 + np.flatnonzero(np.diff(owners))]
        self.index = {key: i for i, key in enumerate(self.ids)}
        self.lexical = PassageIndex(items)

    def lookup(self, query, vector):
        # The best matching passage represents its note; one long note occupies at most one place.
        dense_scores = np.maximum.reduceat(self.vectors @ vector, self.starts)
        dense = [self.ids[i] for i in np.argsort(-dense_scores, kind="stable")[:DEPTH]]
        matches = self.lexical.search(query)
        sparse = list(matches)[:DEPTH]
        values = {}
        for key in dict.fromkeys(dense + sparse):
            passage = matches.get(key)
            values[key] = [float(dense_scores[self.index[key]]), passage.score if passage else 0.0,
                           passage.coverage if passage else 0.0]
        return {"dense": dense, "sparse": sparse, "values": values}


def rank(row, weights, omit=()):
    dense, sparse = ([key for key in row[lane] if key not in omit] for lane in ("dense", "sparse"))
    scores = {}
    for weight, lane in zip(weights, (dense, sparse), strict=True):
        if weight:
            for position, key in enumerate(lane, 1):
                scores[key] = scores.get(key, 0.0) + weight / (RRF_K + position)
    return sorted(scores, key=scores.get, reverse=True)[:5]


def fast_features(row, page, omit=()):
    # All features come from the note text, the question and its two retrieval orders.
    if not page:
        return [0.0] * 7
    key = page[0]
    cosine, bm25, coverage = row["values"].get(key, (0.0, 0.0, 0.0))
    dense, sparse = ([doc for doc in row[lane] if doc not in omit] for lane in ("dense", "sparse"))
    other_cos = next((row["values"][doc][0] for doc in dense if doc != key), cosine)
    other_bm = next((row["values"][doc][1] for doc in sparse if doc != key), 0.0)
    return [cosine, cosine - other_cos, float(np.log1p(bm25)), float(np.log1p(bm25) - np.log1p(other_bm)),
            coverage, int(key in dense[:3] and key in sparse[:3]), int(dense[:1] == sparse[:1] == [key])]


def collect(args):
    corpus = read(args.corpus)
    digest = sha(args.corpus)
    measurement = read(args.vectors.with_suffix(".json"))
    if (RELEASES.get(corpus["version"]) != digest or measurement["corpus_sha256"] != digest or
            measurement["array_sha256"] != sha(args.vectors) or
            measurement["revision"] != "5617a9f61b028005a4858fdac845db406aefb181"):
        raise ValueError("Expected pinned encoder measurements for this corpus")
    with np.load(args.vectors, allow_pickle=False) as arrays:
        if (arrays["doc_ids"].tolist() != [item["id"] for item in corpus["items"]] or
                arrays["case_ids"].tolist() != [case["id"] for case in corpus["cases"]]):
            raise ValueError("Note or question order differs from the frozen corpus")
        index = WideIndex(corpus["items"], arrays["chunk_vectors"], arrays["chunk_doc_indices"])
        queries = arrays["query_vectors"]
        for vectors in (index.vectors, queries):
            if not np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=2e-5):
                raise ValueError("Invalid normalized embeddings")
        rows = [{"id": case["id"], **index.lookup(case["query"], vector)}
                for case, vector in zip(corpus["cases"], queries, strict=True)]
    write(args.out, {"version": corpus["version"], "corpus_sha256": digest, "vector_sha256": sha(args.vectors),
                     "depth": DEPTH, "rows": rows})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "vectors", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    collect(parser.parse_args())
