"""Score frozen case IDs and export sanitized ranks from the app and QLVB runners."""

import argparse
from collections import Counter, defaultdict
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import re
import statistics
import sys
import unicodedata


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenario_matrix import FACETS, in_scope


LANES = ("default", "approximate", "qlvb", "three_plus_two")
DEPTHS = (1, 3, 5)
TIMINGS = ("default_ms", "click_ms", "qlvb_embedding_ms", "qlvb_retrieval_ms")
APP_RANKINGS = {"lexical", "bge"}
APP_LANES = ("default", "approximate")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def index(rows, label):
    result = {row["id"]: row for row in rows}
    require(len(result) == len(rows) and all(isinstance(key, str) and key for key in result),
            f"{label}: missing or duplicate ID")
    return result


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def write_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".pending")
    temporary.write_text(content, encoding="utf-8", newline="\n")
    temporary.replace(path)


def valid_ids(ids, eligible, label, limit=None):
    require(isinstance(ids, list) and all(isinstance(key, str) and key in eligible for key in ids),
            f"{label}: invalid or out-of-scope note ID")
    require(len(ids) == len(set(ids)) and (limit is None or len(ids) <= limit),
            f"{label}: duplicate or excess note IDs")
    return ids


def eligible_by_case(cases, items):
    cache = {}
    result = {}
    for case in cases.values():
        filters = case.get("filters", {})
        require(not set(filters) - {"owner", "exclude", *FACETS}, f"{case['id']}: unknown filter")
        scope = tuple(sorted(filters.items()))
        if scope not in cache:
            cache[scope] = {key for key, item in items.items() if in_scope(item, filters)}
        eligible = cache[scope]
        valid_ids(case["accept"], eligible, f"{case['id']} gold")
        result[case["id"]] = eligible
    return result


def hybrid(app_page, qlvb_page):
    first = app_page[:3]
    extra = [key for key in qlvb_page if key not in first][:2]
    fallback = [key for key in app_page[3:5] if key not in extra]
    return first + extra + fallback[:2 - len(extra)]


def valid_ms(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def local_metadata(stock, ranks):
    app_parameters = stock["app"].get("candidate_parameters", {})
    model = ranks["meta"].get("model", {})
    local_bge = app_parameters.get("bge_status") in {
        "pinned model warmed", "explicitly disabled", "local pinned files unavailable",
    }
    return (local_bge and app_parameters.get("quote_evidence") is False
            and str(model.get("device", "")).upper() == "CPU"
            and model.get("model") == "BAAI/bge-m3" and bool(model.get("weights_sha256")))


def snippet_text(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def answer_visibility(case, default, approximate):
    reference = case["reference_doc"]
    answers = [snippet_text(answer) for answer in case["answers"]]
    patterns = [re.compile(rf"(?<!\w){re.escape(answer)}(?!\w)") for answer in answers if answer]
    visible = {}
    for label, page in zip(APP_LANES, (default, approximate), strict=True):
        hit = next((item for item in page["hits"][:5] if item["id"] == reference), None)
        snippets = [snippet_text(evidence["snippet"]) for evidence in hit["evidence"]] if hit else []
        visible[label] = any(pattern.search(snippet) for snippet in snippets for pattern in patterns)
    return visible


def export_positions(stock, ranks, digest, cases, items, scopes):
    require(stock["corpus"]["sha256"] == ranks["corpus_sha256"] == digest,
            "App and QLVB receipts must come from this exact frozen corpus")
    require(stock["corpus"]["cases"] == len(cases) and stock["corpus"]["notes"] == len(items),
            "App corpus counts differ from the frozen corpus")
    app_by_id = index(stock["results"], "App receipt")
    qlvb_by_id = index(ranks["cases"], "QLVB receipt")
    require(app_by_id.keys() == qlvb_by_id.keys() == cases.keys(), "Incomplete app or QLVB receipt")
    local = local_metadata(stock, ranks)
    records = []
    for key, case in cases.items():
        app = app_by_id[key]
        native = qlvb_by_id[key]
        filters = case.get("filters", {})
        for field in ("query", "accept", "kind", "suite"):
            if field in case:
                require(app.get(field) == case[field], f"{key}: app {field} differs from frozen case")
        require(app.get("filters", {}) == filters, f"{key}: app scope changed")
        eligible = scopes[key]
        require(type(native["scope_size"]) is int and native["scope_size"] == len(eligible),
                f"{key}: QLVB scope size changed")
        native_ids = valid_ids(native["ranked"], eligible, f"{key} QLVB")[:5]
        default = app["default"]
        expanded = app["expanded"]
        offered = app["offered"]
        require(type(offered) is bool and default["can_expand"] is offered and offered == (expanded is not None),
                f"{key}: app click state disagrees with button")
        require(default["ranking"] == "lexical", f"{key}: unexpected default ranking")
        if expanded is not None:
            require(expanded["can_expand"] is False and expanded["ranking"] in APP_RANKINGS,
                    f"{key}: unexpected expanded ranking or click state")
        for lane in (default, expanded):
            if lane is None:
                continue
            seen = set()
            for page in (lane, *lane.get("following_pages", [])):
                page_ids = valid_ids(page["ids"], eligible, f"{key} app", stock["app"]["page_limit"])
                require(page_ids[:5] == page["top5"] and seen.isdisjoint(page_ids),
                        f"{key}: inconsistent app result page")
                require([hit["id"] for hit in page["hits"]] == page_ids,
                        f"{key}: app evidence order differs from app result order")
                seen.update(page_ids)
        approximate = expanded["top5"] if offered else default["top5"]
        record = {
            "id": key, "corpus_sha256": digest,
            "default": default["top5"], "approximate": approximate, "qlvb": native_ids,
            "three_plus_two": hybrid(approximate, native_ids),
            "offered": offered, "expanded_ranking": expanded["ranking"] if offered else None,
            "default_ms": default["latency_ms"], "click_ms": expanded["latency_ms"] if offered else None,
            "qlvb_embedding_ms": native["embedding_ms"], "qlvb_retrieval_ms": native["retrieval_ms"],
            "qlvb_semantic_lane": native["semantic_lane"], "local_api_free": local,
        }
        if case["dataset"] == "mlqa" and case["accept"]:
            record["mlqa_answer_visible"] = answer_visibility(case, default, expanded if offered else default)
        records.append(record)
    return records


def bind_positions(records, digest, cases, scopes):
    positions = index(records, "Positions")
    require(positions.keys() == cases.keys(), "Positions must have exactly the frozen case IDs")
    for key, row in positions.items():
        case = cases[key]
        require(row["corpus_sha256"] == digest, f"{key}: positions belong to a different corpus")
        for lane in LANES:
            valid_ids(row[lane], scopes[key], f"{key} {lane}", 5)
        require(row["three_plus_two"] == hybrid(row["approximate"], row["qlvb"]),
                f"{key}: invalid 3+2 ranks")
        for field in ("offered", "qlvb_semantic_lane", "local_api_free"):
            require(field not in row or type(row[field]) is bool, f"{key}: invalid {field}")
        if row.get("offered") is False:
            require(row["default"] == row["approximate"] and row.get("click_ms") is None
                    and row.get("expanded_ranking") is None, f"{key}: expansion without a button")
        require(row.get("expanded_ranking") in APP_RANKINGS | {None}, f"{key}: unknown expanded ranking")
        for field in TIMINGS:
            require(row.get(field) is None or valid_ms(row[field]), f"{key}: invalid {field}")
        if "mlqa_answer_visible" in row:
            visible = row["mlqa_answer_visible"]
            require(case["dataset"] == "mlqa" and case["accept"] and isinstance(visible, dict)
                    and visible.keys() == set(APP_LANES), f"{key}: unexpected MLQA answer visibility")
            reference = case["reference_doc"]
            require(reference in case["accept"] and all(
                type(visible[lane]) is bool and (not visible[lane] or reference in row[lane])
                for lane in APP_LANES
            ), f"{key}: invalid MLQA answer visibility")
            if row.get("offered") is False:
                require(visible["default"] == visible["approximate"], f"{key}: visibility changed without a click")
    return [(case, positions[key]) for key, case in cases.items()]


def hit(case, positions, lane, depth):
    return bool(set(case["accept"]).intersection(positions[lane][:depth]))


def group(rows):
    supported = [(case, row) for case, row in rows if case["accept"]]
    missing = [row for case, row in rows if not case["accept"]]
    return {
        lane: {
            "questions": len(rows), "supported": len(supported), "missing": len(missing),
            **{f"hit{depth}": sum(hit(case, row, lane, depth) for case, row in supported) for depth in DEPTHS},
            "suggested_when_missing": sum(bool(row[lane]) for row in missing),
            "empty_when_supported": sum(not row[lane] for _, row in supported),
        }
        for lane in LANES
    }


def grouped(rows, field):
    groups = defaultdict(list)
    for case, row in rows:
        groups[case[field]].append((case, row))
    return {key: group(value) for key, value in sorted(groups.items())}


def paired(rows, left, right, depth):
    transitions = Counter((hit(case, row, left, depth), hit(case, row, right, depth))
                          for case, row in rows if case["accept"])
    return {"gained": transitions[False, True], "lost": transitions[True, False],
            "both": transitions[True, True], "neither": transitions[False, False]}


def latency(values):
    ordered = sorted(value for value in values if value is not None)
    return {
        "n": len(ordered),
        "median_ms": round(statistics.median(ordered), 3) if ordered else None,
        "p95_ms": round(ordered[math.ceil(.95 * len(ordered)) - 1], 3) if ordered else None,
    }


def sum_ms(*values):
    return sum(values) if all(value is not None for value in values) else None


def timings(rows):
    def approximate(row):
        if row.get("offered") is None:
            return None
        return sum_ms(row.get("default_ms"), row.get("click_ms") if row["offered"] else 0)

    def qlvb(row):
        return sum_ms(row.get("qlvb_embedding_ms"), row.get("qlvb_retrieval_ms"))

    return {
        "default_request": latency(row.get("default_ms") for _, row in rows),
        "click_request_only": latency(row.get("click_ms") for _, row in rows if row.get("offered") is True),
        "approximate_total_requests": latency(approximate(row) for _, row in rows),
        "qlvb_embedding": latency(row.get("qlvb_embedding_ms") for _, row in rows),
        "qlvb_retrieval": latency(row.get("qlvb_retrieval_ms") for _, row in rows),
        "qlvb_measured_total": latency(qlvb(row) for _, row in rows),
        "three_plus_two_sequential_estimate": latency(sum_ms(approximate(row), qlvb(row)) for _, row in rows),
    }


def summarize_answer_visibility(rows):
    tested = [(case, row) for case, row in rows if "mlqa_answer_visible" in row]
    return {
        lane: {
            "tested": len(tested),
            "gold_doc_top5": sum(case["reference_doc"] in row[lane] for case, row in tested),
            "published_answer_text_visible": sum(row["mlqa_answer_visible"][lane] for _, row in tested),
        }
        for lane in APP_LANES
    }


def score(rows, digest, item_count, receipt_sha):
    offered_known = sum("offered" in row for _, row in rows)
    ranking_known = sum("expanded_ranking" in row for _, row in rows)
    rankings = Counter(row["expanded_ranking"] for _, row in rows if row.get("expanded_ranking"))
    return {
        "corpus": {"sha256": digest, "cases": len(rows), "notes": item_count},
        "sha256": {"corpus": digest, "positions": receipt_sha},
        "overall": group(rows),
        "by_source": grouped(rows, "dataset"),
        "by_kind": grouped(rows, "kind"),
        "by_category": grouped([(case, row) for case, row in rows
                                if case["dataset"] == "webfaq" and case.get("category")], "category"),
        "pairs": {f"{left}__{right}": {f"hit{depth}": paired(rows, left, right, depth) for depth in DEPTHS}
                  for left, right in combinations(LANES, 2)},
        "offered": sum(row.get("offered") is True for _, row in rows) if offered_known else None,
        "offered_known": offered_known,
        "actual_bge": rankings["bge"] if ranking_known == len(rows) else None,
        "expanded_ranking": dict(sorted(rankings.items())),
        "api_cost_usd": 0 if rows and all(row.get("local_api_free") is True for _, row in rows) else None,
        "latency": timings(rows),
        "mlqa_answer_visible": summarize_answer_visibility(rows),
        "protocol": {
            "hit": "At least one frozen gold note ID appears within the first k results.",
            "missing": "Empty gold is excluded from hits and paired comparisons; any result is counted separately.",
            "approximate": "Clicked page when offered; first app page otherwise.",
            "three_plus_two": "Up to three post-click app notes, then up to two new QLVB notes, then remaining slots from app ranks four and five.",
            "latency": "Warm local runner timings in ms; P95 uses nearest rank. The 3+2 sequential sum combines separate measured runs and excludes browser and reading time.",
            "api_cost": "Confirmed local inference only; excludes hardware, downloads, and preparation.",
            "mlqa_answer_visible": "Published MLQA answer text occurs in an evidence preview for the reference note in the top five. This does not assess whether the system answered correctly.",
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "positions", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--stock", type=Path)
    parser.add_argument("--ranks", type=Path)
    args = parser.parse_args()
    if (args.stock is None) != (args.ranks is None):
        parser.error("--stock and --ranks must be provided together")
    if len({path.resolve() for path in vars(args).values() if path is not None}) != (
        5 if args.stock is not None else 3
    ):
        parser.error("All input and output paths must be distinct")
    contents = args.corpus.read_bytes()
    digest = hashlib.sha256(contents).hexdigest()
    corpus = json.loads(contents.decode("utf-8-sig"))
    cases = index(corpus["cases"], "Corpus cases")
    items = index(corpus["items"], "Corpus notes")
    require(cases and items, "The frozen corpus must contain cases and notes")
    scopes = eligible_by_case(cases, items)
    if args.stock:
        records = export_positions(read_json(args.stock), read_json(args.ranks), digest, cases, items, scopes)
        rows = bind_positions(records, digest, cases, scopes)
        write_text(args.positions, "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in records))
    else:
        rows = bind_positions(read_jsonl(args.positions), digest, cases, scopes)
    receipt_sha = hashlib.sha256(args.positions.read_bytes()).hexdigest()
    summary = score(rows, digest, len(items), receipt_sha)
    write_text(args.out, json.dumps(summary, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
