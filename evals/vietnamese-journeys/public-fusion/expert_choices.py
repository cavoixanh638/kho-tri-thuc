"""Collect alternative pages on explicit request without consulting the answers."""

import argparse
import hashlib
from pathlib import Path
import sys
from time import perf_counter

from button_flow import check_ids, keyed
from encode_pool import ROOT, read, sha
from passage_index import PassageIndex
from passage_scores import BASE_POLICY, implementation
from replay import HERE, RELEASES, reranked, write


POLICY = HERE / "expert-policy.json"
PRIOR_HASHES = {
    604: "c529a3ba055875a395126ce1cddd55f72c595dbb37d84b836ed04e866d3245eb",
    1000: "21368400d535fc75c8668f47201a1fd4959562b1ae31f66535e4a828ec8d1333",
}


def add_candidate(page, candidate, accepted):
    if not accepted:
        return page
    return [*page[:4], candidate]


def check_candidate(query, candidate, matches, page, index, model, policy, batches):
    if not candidate or candidate in page:
        return None
    new = matches[candidate]
    if new.coverage < policy["passage_coverage"]:
        return None
    fifth = page[4] if len(page) == 5 else None
    old = matches.get(fifth)
    if fifth and new.score <= (old.score if old else 0):
        return None
    batch = (candidate, fifth)
    if batch not in batches:
        texts = [new.text]
        if fifth:
            texts.append(old.text if old else index.fallback(fifth))
        start = perf_counter()
        logits = model.scores(query, texts)
        batches[batch] = (logits, (perf_counter() - start) * 1000)
    logits, elapsed = batches[batch]
    accepted = (logits[0] >= policy["passage_min_logit"] and
                (fifth is None or logits[0] - logits[1] >= policy["passage_min_lead"]))
    return {"accepted": accepted, "candidate_logit": logits[0], "fifth": fifth,
            "fifth_logit": logits[1] if fifth else None, "model_ms": round(elapsed, 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("corpus", "signals", "prior", "base-policy", "model-dir", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    corpus, signals, prior = read(args.corpus), read(args.signals), read(args.prior)
    policy, base = read(POLICY), read(args.base_policy)
    cases, rows, previous = keyed(corpus["cases"], "cases"), keyed(signals["cases"], "signals"), keyed(prior["rows"], "prior")
    check_ids(cases, rows, "signals")
    check_ids(cases, previous, "prior")
    checksum = sha(args.corpus)
    n = len(cases)
    if (RELEASES.get(corpus["version"]) != checksum or prior["corpus_sha256"] != checksum
            or signals["corpus_sha256"] != checksum or sha(args.signals) != read(HERE / f"summary-{n}.json")["signals_sha256"]
            or sha(args.base_policy) != BASE_POLICY or prior["policy_sha256"] != policy["prior_policy_sha256"]
            or sha(args.prior) != PRIOR_HASHES[n]):
        raise ValueError("Expected the two published search runs on the same bank")

    sys.path.insert(0, str(ROOT / "apps/backend"))
    from search import prepare_bge, reranking
    if prepare_bge.MODEL_REVISION != policy["model_revision"] or not all(
        prepare_bge.matches_pin(args.model_dir / name, size, digest)
        for name, (size, digest) in prepare_bge.MODEL_FILES.items()
    ):
        raise ValueError("Unexpected or incomplete BGE model")
    model = reranking._BgeReranker(args.model_dir)
    model.scores("tìm nguồn", ["ghi chú đã lưu"])
    start = perf_counter()
    index = PassageIndex(corpus["items"])
    build_ms = (perf_counter() - start) * 1000
    decisions = []
    for key, case in cases.items():
        row = rows[key]
        early, prior_page = previous[key]["new_page"], previous[key]["new_explore"]
        whole = reranked(row, base["app_weight"], base["qlvb_weight"])
        query = case["query"].strip()
        start = perf_counter()
        matches = index.search(query)
        lookup_ms = (perf_counter() - start) * 1000
        candidate = next(iter(matches), None)
        batches = {}
        p = check_candidate(query, candidate, matches, prior_page, index, model, policy, batches)
        u = check_candidate(query, candidate, matches, whole, index, model, policy, batches)
        raw = sorted(zip(row["ids"], row["logits"], strict=True), key=lambda pair: pair[1], reverse=True)
        three = [doc for doc, _ in raw if doc not in early][:3] if early else prior_page
        top = matches.get(candidate)
        decisions.append({"id": key, "early": early, "previous": prior_page, "universal": whole,
                          "slot_previous": add_candidate(prior_page, candidate, p and p["accepted"]),
                          "slot_universal": add_candidate(whole, candidate, u and u["accepted"]),
                          "other_three": three, "candidate": candidate, "coverage": round(top.coverage, 8) if top else None,
                          "passage_sha256": hashlib.sha256(top.text.encode()).hexdigest() if top else None,
                          "checks": {"previous": p, "universal": u}, "lookup_ms": round(lookup_ms, 3)})
    write(args.out, {"version": corpus["version"], "corpus_sha256": checksum, "policy_sha256": sha(POLICY),
                     "prior_sha256": sha(args.prior), "signals_sha256": sha(args.signals),
                     "code_sha256": implementation("expert_choices.py", "passage_index.py", "terms.py"),
                     "index_build_ms": round(build_ms, 3), "rows": decisions})
    print(f"Collected {len(decisions)} alternative search pages")


if __name__ == "__main__":
    main()
