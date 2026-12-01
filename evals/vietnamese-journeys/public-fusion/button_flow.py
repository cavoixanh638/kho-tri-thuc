"""Measure saved search rankings under two explicit click scenarios."""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import statistics


DEPTHS = (1, 3, 5)
CLICK_LANES = ("app", "qlvb", "promote_within_five", "reranked", "coverage_gate", "strict_gate")
POSITION_LANES = ("default", "three_plus_two", "one_plus_qlvb", *CLICK_LANES)
SCENARIOS = ("offered_only", "offered_or_empty")


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def keyed(rows, label):
    result = {}
    for row in rows:
        key = row["id"]
        if not isinstance(key, str) or not key or key in result:
            raise ValueError(f"{label}: invalid or duplicate ID {key!r}")
        result[key] = row
    return result


def document_ids(values, items, label, max_count=None):
    if (not isinstance(values, list)
            or (max_count is not None and len(values) > max_count)
            or any(not isinstance(value, str) or value not in items for value in values)
            or len(values) != len(set(values))):
        raise ValueError(f"{label}: invalid document list")
    return values


def app_pages(path, corpus_sha):
    if path.suffix.lower() == ".jsonl":
        with path.open(encoding="utf-8-sig") as stream:
            rows = keyed((json.loads(line) for line in stream), "app")
        for key, row in rows.items():
            if row.get("corpus_sha256", corpus_sha) != corpus_sha:
                raise ValueError(f"app {key}: mismatched corpus SHA-256")
            yield {"id": key, "offered": row["offered"], "default": row["default"],
                   "app": row["approx"] if "approx" in row else row["approximate"]}
        return

    raw = read(path)
    if raw["corpus"]["sha256"] != corpus_sha:
        raise ValueError("app: mismatched corpus SHA-256")
    for row in raw["results"]:
        offered = row["offered"]
        default, expanded = row["default"], row["expanded"]
        if offered is not default.get("can_expand", offered) or offered != (expanded is not None):
            raise ValueError(f"app {row['id']}: inconsistent button state")
        yield {"id": row["id"], "offered": offered, "default": default["ids"],
               "app": (expanded if offered else default)["ids"]}


def check_ids(cases, rows, label):
    if cases.keys() != rows.keys():
        missing = sorted(cases.keys() - rows.keys())
        extra = sorted(rows.keys() - cases.keys())
        raise ValueError(f"{label}: expected {len(cases)} case IDs, got {len(rows)}; "
                         f"missing ({len(missing)}): {missing[:5]}, extra ({len(extra)}): {extra[:5]}")


def load(args, corpus_sha):
    corpus, signals = read(args.corpus), read(args.signals)
    if signals["corpus_sha256"] != corpus_sha or signals["version"] != corpus["version"]:
        raise ValueError("signals: mismatched corpus SHA-256 or version")
    items = keyed(corpus["items"], "corpus items")
    cases = keyed(corpus["cases"], "corpus cases")
    if not items or not cases:
        raise ValueError("corpus: expected items and cases")
    app = keyed(app_pages(args.app, corpus_sha), "app")
    positions = keyed(read(args.positions), "positions")
    timing = keyed(signals["cases"], "signals")
    for label, rows in (("app", app), ("positions", positions), ("signals", timing)):
        check_ids(cases, rows, label)

    prepared = []
    for key, case in cases.items():
        kind = case["kind"]
        if not isinstance(kind, str) or not kind:
            raise ValueError(f"{key}: invalid kind")
        gold = set(document_ids(case["accept"], items, f"{key}/accept"))
        page, ranks, signal = app[key], positions[key], timing[key]
        offered = page["offered"]
        if type(offered) is not bool:
            raise ValueError(f"{key}: offered must be a boolean")
        for lane in ("default", "app"):
            document_ids(page[lane], items, f"{key}/app/{lane}")
            if page[lane][:5] != ranks[lane]:
                raise ValueError(f"{key}: app receipt disagrees with replay {lane} lane")
        if not offered and page["default"] != page["app"]:
            raise ValueError(f"{key}: expanded app results without a button")
        for lane in POSITION_LANES:
            document_ids(ranks[lane], items, f"{key}/positions/{lane}", max_count=5)
        candidates = document_ids(signal["ids"], items, f"{key}/signals/ids")
        for lane in ("default", "app", "qlvb"):
            if signal[lane][:5] != ranks[lane]:
                raise ValueError(f"{key}: signals disagree with replay {lane} lane")
        reranked = ranks["reranked"]
        if (not set(reranked) <= set(candidates)
                or any(ranks[lane] and ranks[lane] != reranked for lane in ("coverage_gate", "strict_gate"))):
            raise ValueError(f"{key}: inconsistent replay of BGE candidates")
        elapsed = signal["rerank_ms"]
        if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
            raise ValueError(f"{key}: invalid rerank_ms")
        prepared.append((kind, gold, offered, ranks, elapsed if candidates else None))
    return corpus["version"], prepared


def click_counts():
    return {"total": 0, "supported": 0, "missing": 0,
            "extra": 0, "extra_supported": 0, "extra_missing": 0}


def page_counts():
    return Counter(questions=0, supported=0, missing=0, hit1=0, hit3=0, hit5=0,
                   missing_shown=0, missing_empty=0, supported_empty=0)


def measure(prepared, scenario):
    groups = {}
    elapsed = []
    second_click = {"offered": 0, "source_in_five": 0, "supported_without_source_in_five": 0, "missing_shown": 0}
    for kind, gold, offered, ranks, rerank_ms in prepared:
        extra = scenario == "offered_or_empty" and not offered and not ranks["default"]
        clicked = offered or extra
        if clicked and rerank_ms is not None:
            elapsed.append(rerank_ms)
        if clicked and not ranks["coverage_gate"] and ranks["reranked"]:
            second_click["offered"] += 1
            if not gold:
                second_click["missing_shown"] += 1
            elif gold.intersection(ranks["reranked"]):
                second_click["source_in_five"] += 1
            else:
                second_click["supported_without_source_in_five"] += 1
        for group in ("all", f"kind/{kind}"):
            if group not in groups:
                groups[group] = {"clicks": click_counts(), "counts": {lane: page_counts() for lane in CLICK_LANES}}
            clicks = groups[group]["clicks"]
            if clicked:
                clicks["total"] += 1
                clicks["supported" if gold else "missing"] += 1
            if extra:
                clicks["extra"] += 1
                clicks["extra_supported" if gold else "extra_missing"] += 1
            for lane, counts in groups[group]["counts"].items():
                ids = ranks[lane] if clicked else ranks["default"]
                counts.update(questions=1, supported=bool(gold), missing=not gold,
                              missing_shown=not gold and bool(ids), missing_empty=not gold and not ids,
                              supported_empty=bool(gold) and not ids)
                if gold:
                    for depth in DEPTHS:
                        counts[f"hit{depth}"] += bool(gold.intersection(ids[:depth]))
    elapsed.sort()
    return {"groups": groups, "second_click_after_coverage_gate": second_click, "bge_model_only": {
        "timed_calls": len(elapsed), "median_ms": statistics.median(elapsed) if elapsed else None,
        "p95_ms": elapsed[math.ceil(.95 * len(elapsed)) - 1] if elapsed else None,
    }}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--app", required=True, type=Path, help="Raw app-results.json or public positions.jsonl")
    parser.add_argument("--positions", required=True, type=Path, help="Positions exported by replay.py evaluate")
    parser.add_argument("--signals", required=True, type=Path, help="Complete signals exported by replay.py extract")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    inputs = {label: getattr(args, label) for label in ("corpus", "app", "positions", "signals")}
    if args.out.resolve() in {path.resolve() for path in inputs.values()}:
        parser.error("--out must be separate from the inputs")
    try:
        pins = {label: sha(path) for label, path in inputs.items()}
        version, prepared = load(args, pins["corpus"])
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))

    output = {
        "version": version,
        "input_sha256": pins,
        "method": {
            "offered_only": "Click whenever the app offered the button, otherwise use the default page.",
            "offered_or_empty": "Also simulate a click when the button was absent and the default page was empty. "
                                "Use the saved lanes. The app lane has no additional expanded results for those cases.",
            "hit_denominator": "supported",
            "second_click": "When the coverage gate withheld the page, explicitly reveal the same cached BGE list.",
            "bge_model_only": "Saved BGE time for simulated clicks with candidates. P95 uses nearest rank.",
        },
        "scenarios": {name: measure(prepared, name) for name in SCENARIOS},
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pending = args.out.with_suffix(args.out.suffix + ".pending")
    with pending.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(output, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    pending.replace(args.out)


if __name__ == "__main__":
    main()
