"""Score the published candidate lists against the frozen source references."""

import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path

from build import check, json_file, write


HERE = Path(__file__).resolve().parent
METHODS = ("default", "approx", "three_plus_two", "qlvb", "quote")


def summarize(rows, method):
    supported = [r for r in rows if r["accept"]]
    missing = [r for r in rows if not r["accept"]]

    def hits(depth):
        return sum(bool(set(r["accept"]).intersection(r[method][:depth])) for r in supported)

    return dict(questions=len(rows), supported=len(supported), hit1=hits(1), hit3=hits(3),
                hit5=hits(5), missing=len(missing),
                suggested_when_missing=sum(bool(r[method]) for r in missing),
                empty_when_supported=sum(not r[method] for r in supported))


def paired(rows, left, right):
    comparisons = [(bool(set(r["accept"]).intersection(r[left])),
                    bool(set(r["accept"]).intersection(r[right]))) for r in rows if r["accept"]]
    return dict(both=comparisons.count((True, True)), gained=comparisons.count((False, True)),
                lost=comparisons.count((True, False)), neither=comparisons.count((False, False)))


def latency(values):
    values = sorted(v for v in values if v is not None)
    if not values:
        return dict(n=0, median_ms=None, p95_ms=None)
    return dict(n=len(values), median_ms=round(statistics.median(values), 3),
                p95_ms=values[math.ceil(.95 * len(values)) - 1])


def missed_sources(rows):
    supported = [r for r in rows if r["accept"]]
    missed = [r for r in supported if not set(r["accept"]).intersection(r["approx"])]
    recovered = [r for r in missed if set(r["accept"]).intersection(r["three_plus_two"])]
    return {
        "outside_stock_top5": len(missed),
        "at_stock_rank_6_to_25": sum(5 < (r["stock_reference_rank"] or 0) <= 25 for r in missed),
        "at_stock_rank_26_to_75": sum(25 < (r["stock_reference_rank"] or 0) <= 75 for r in missed),
        "absent_from_visited_pages": sum(r["stock_reference_rank"] is None for r in missed),
        "unseen_reference_with_next_page": sum(r["stock_reference_rank"] is None and r["stock_has_more"] for r in missed),
        "recovered_by_three_plus_two": len(recovered),
        "recovered_from_lower_stock_ranks": sum(r["stock_reference_rank"] is not None for r in recovered),
        "recovered_from_outside_visited_stock_pages": sum(r["stock_reference_rank"] is None for r in recovered),
    }


def verify_labels(rows):
    counts = {}
    for kind in ("yes", "no", "withheld", "lookup"):
        group = [r for r in rows if r["kind"] == kind]
        attempted = [r for r in group if r["reader_click_ms"] is not None]
        counts[kind] = {
            "cases": len(group),
            "button_available": sum(r["offered"] for r in group),
            "reader_attempted": len(attempted),
            "reader_checked": sum(r["quote_state"] == "checked" for r in attempted),
            "showed_verified_label": sum(r["first_verified_label"] is not None for r in group),
            "empty_after_check": sum(r["quote_state"] == "checked" and not r["quote"] for r in group),
            "top_label_and_reference": (
                sum(r["first_verified_label"] == kind and r["first_verified_source"] in r["accept"] for r in group)
                if kind in ("yes", "no") else None
            ),
        }
    return counts


def score(corpus, receipts):
    cases = {case["id"]: case for case in corpus["cases"]}
    items = {n["id"] for n in corpus["items"]}
    check(len(cases) == 604 and len(receipts) == len(cases) and {r["id"] for r in receipts} == cases.keys(),
          "Missing, duplicated or unexpected question")
    rows = []
    for record in receipts:
        case = cases[record["id"]]
        for method in METHODS:
            ids = record[method]
            check(len(ids) <= 5 and len(ids) == len(set(ids)) and set(ids) <= items,
                  f"Invalid notes for {case['id']}")
        check(record["approx"] == record["default"] or record["offered"], "Expanded without a button")
        first = record["approx"][:3]
        check(record["three_plus_two"][:len(first)] == first, "First group changed")
        rows.append({**record, **{k: case[k] for k in ("accept", "suite", "kind", "dataset")}})

    def group(subset):
        return {method: summarize(subset, method) for method in METHODS}

    def by(field):
        values = sorted({r[field] for r in rows})
        return {value: group([r for r in rows if r[field] == value]) for value in values}

    return dict(
        corpus=corpus["version"], questions=len(rows), notes=len(items), overall=group(rows),
        by_suite=by("suite"), by_source=by("dataset"), by_kind=by("kind"),
        missed_sources=missed_sources(rows),
        verified_labels=verify_labels(rows),
        pairs={"default__approx": paired(rows, "default", "approx"),
               **{"approx__" + other: paired(rows, "approx", other) for other in ("three_plus_two", "quote", "qlvb")}},
        offered=sum(r["offered"] for r in rows),
        latency={k: latency([r[k] for r in rows]) for k in (
            "default_ms", "click_ms", "qlvb_ms", "quote_click_ms", "reader_click_ms"
        )},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--positions", type=Path, default=HERE / "positions.jsonl")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    digest = hashlib.sha256(args.corpus.read_bytes()).hexdigest()
    check(digest == "feb9dca5b9f0ce1b8cdd26784f3acacb4f6d34fab1f3372cbfaede92c7eec301",
          "Expected the frozen set of 604 public questions")
    rows = [json.loads(s) for s in args.positions.read_text(encoding="utf8").splitlines() if s.strip()]
    write(args.out, score(json_file(args.corpus), rows))


if __name__ == "__main__":
    main()
