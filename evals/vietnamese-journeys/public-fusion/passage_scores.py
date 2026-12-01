"""Collect passage evidence only when the published two-system search abstains."""

import argparse
import hashlib
import math
from pathlib import Path
import sys
from time import perf_counter

from button_flow import app_pages, check_ids, keyed
from encode_pool import ROOT, read, sha
from passage_index import PassageIndex
from replay import HERE, RELEASES, code_pins, confidence, features, reranked, write


BASE_POLICY = "2efbf91ffbed5b61fc78f7054af986094738c0c9b4e948c06bea7e7d0b59f840"
MODEL_REVISION = "6f5ff65298512715a1e669753bc754d2bc8f367b"


def implementation(*files):
    return {name: hashlib.sha256((HERE / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for name in files}


def open_bank(args):
    corpus = read(args.corpus)
    digest = sha(args.corpus)
    version = corpus["version"]
    if RELEASES.get(version) != digest or sha(args.base_policy) != BASE_POLICY:
        raise ValueError("Expected a published question bank and its frozen base policy")
    base_policy = read(args.base_policy)
    signals = read(args.signals)
    cases = keyed(corpus["cases"], "cases")
    recorded = read(HERE / f"summary-{len(cases)}.json")
    if (signals["corpus_sha256"] != digest or signals["version"] != version or
            recorded["signals_sha256"] != sha(args.signals) or base_policy["code_sha256"] != code_pins()):
        raise ValueError("Input signals differ from the published run")
    app = keyed(app_pages(args.app, digest), "app")
    rows = keyed(signals["cases"], "signals")
    check_ids(cases, rows, "signals")
    check_ids(cases, app, "app")
    baseline = {}
    for key, row in rows.items():
        if app[key]["default"][:5] != row["default"] or app[key]["app"][:5] != row["app"][:5]:
            raise ValueError(f"App and base signals differ for {key}")
        clicked = app[key]["offered"] or not row["default"]
        if clicked:
            explore = reranked(row, base_policy["app_weight"], base_policy["qlvb_weight"])
            probability = float(confidence(features(row, explore), base_policy["gate_model"]))
            page = explore if probability >= base_policy["coverage_threshold"] else []
        else:
            page = explore = row["default"]
        baseline[key] = {"clicked": bool(clicked), "page": page, "explore": explore}
    return corpus, cases, rows, baseline


def select_passages(index, query, row, original):
    matches = index.search(query)
    pool = set(row["ids"])
    chosen = list(original[:1])
    agree = bool(row["app"] and row["qlvb"] and row["app"][0] == row["qlvb"][0])
    allowed = pool if agree else set(row["qlvb"][:25] + row["app"][:25])
    next_note = next((doc for doc in matches if doc in allowed and doc not in chosen), None)
    if next_note:
        chosen.append(next_note)
    if not agree:
        extra = next((doc for doc in matches if doc not in pool and doc not in chosen), None)
        if extra:
            chosen.append(extra)
    selected = []
    for doc in chosen:
        passage = matches.get(doc)
        snippet = passage.text if passage else index.fallback(doc)
        if snippet:
            selected.append((doc, snippet, passage.coverage if passage else 0.0))
    return selected, agree


def collect(args):
    corpus, cases, signals, old = open_bank(args)
    sys.path.insert(0, str(ROOT / "apps/backend"))
    from search import prepare_bge, reranking

    if prepare_bge.MODEL_REVISION != MODEL_REVISION or not all(
        prepare_bge.matches_pin(args.model_dir / name, size, digest)
        for name, (size, digest) in prepare_bge.MODEL_FILES.items()
    ):
        raise ValueError("Unexpected BGE model files")
    model = reranking._BgeReranker(args.model_dir)
    model.scores("tìm ghi chú", ["ghi chú trong kho"])
    start = perf_counter()
    index = PassageIndex(corpus["items"])
    build_ms = (perf_counter() - start) * 1000
    rows = []
    for key, base in old.items():
        if not base["clicked"] or base["page"]:
            continue
        query = cases[key]["query"].strip()
        start = perf_counter()
        selected, agree = select_passages(index, query, signals[key], base["explore"])
        fetch_ms = (perf_counter() - start) * 1000
        start = perf_counter()
        logits = model.scores(query, [item[1] for item in selected]) if selected else ()
        model_ms = (perf_counter() - start) * 1000
        choices = []
        for (doc, snippet, cover), logit in zip(selected, logits, strict=True):
            if not math.isfinite(logit):
                raise ValueError("Non-finite BGE score")
            choices.append({"doc": doc, "passage_sha256": hashlib.sha256(snippet.encode()).hexdigest(),
                            "coverage": round(cover, 8), "logit": round(logit, 6)})
        rows.append({"id": key, "agree": agree, "choices": choices,
                     "lookup_ms": round(fetch_ms, 3), "model_ms": round(model_ms, 3)})
        if len(rows) % 25 == 0:
            print(f"Scored {len(rows)} uncertain searches", flush=True)
    write(args.out, {"version": corpus["version"], "corpus_sha256": sha(args.corpus),
                     "signals_sha256": sha(args.signals), "base_policy_sha256": BASE_POLICY,
                     "button_sha256": sha(args.app), "model_revision": MODEL_REVISION,
                     "code_sha256": implementation("passage_index.py", "passage_scores.py"),
                     "index_build_ms": round(build_ms, 3), "cases": rows})
    print(f"Saved evidence for {len(rows)} searches", flush=True)


def bank_arguments(parser):
    for key in ("corpus", "signals", "app", "base-policy"):
        parser.add_argument("--" + key, type=Path, required=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    bank_arguments(parser)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    collect(parser.parse_args())
