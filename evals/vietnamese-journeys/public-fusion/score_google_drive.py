"""Score saved Google Drive search results against the frozen replay."""

import argparse
from hashlib import sha256
import json
from math import ceil, isfinite
from pathlib import Path
import re
from statistics import median

import google_reference as reference
from drive_query_terms import query_terms, read_frozen_bundle, tokens


HERE = Path(__file__).resolve().parent
APP_REPLAY = HERE / "context-replay.zip"
SELECTION = HERE.parent / "public-1000" / "selection.jsonl"
SELECTION_SHA256 = "ae299fcd5c0060645f3975459ce7ed5d841c34da695bca81707bfad6c33987d3"
APP_TOP5 = {"deep_text": 916, "deep_context": 920}
DOCUMENT_ID = re.compile(r"d-[0-9a-f]{22}")
QUERY_INPUT = {
    "original": "original_benchmark_questions",
    "rarest-term": "rarest_indexed_question_token_with_original_fallback",
}


def selected_no_ids(gold):
    data = SELECTION.read_bytes().replace(b"\r\n", b"\n")
    if sha256(data).hexdigest() != SELECTION_SHA256:
        raise ValueError("selection.jsonl must match the frozen selection")
    selection = reference.index(reference.read_rows(data))
    if selection.keys() != {row["case_id"] for row in gold}:
        raise ValueError("selection.jsonl must cover every original case")
    no_ids = set()
    for row in gold:
        selected = selection[row["case_id"]]
        expected = [] if selected["kind"] == "withheld" else [selected["reference_doc"]]
        if row["accept"] != expected:
            raise ValueError("selection.jsonl and the frozen gold disagree on accepted documents")
        if selected["kind"] == "no":
            no_ids.add(row["id"])
    if len(no_ids) != 19:
        raise ValueError("Expected 19 questions labeled 'no'")
    return no_ids


def read_result_rows(data):
    rows = reference.read_rows(data)
    for line, row in enumerate(rows, 1):
        if (not isinstance(row, dict) or set(row) != {"id", "response", "latency_ms"}
                or not isinstance(row["id"], str)):
            raise ValueError(f"Result record {line} must contain id, response and latency_ms")
        elapsed = row["latency_ms"]
        if type(elapsed) not in (int, float) or not isfinite(elapsed) or elapsed < 0:
            raise ValueError(f"Result record {line} has an invalid latency")
        response = row["response"]
        if (not isinstance(response, dict) or set(response) != {"results"}
                or not isinstance(response["results"], list)):
            raise ValueError(f"Result record {line} must contain a response.results list")
        for result in response["results"]:
            if (not isinstance(result, dict) or set(result) != {"id"}
                    or not isinstance(result["id"], str) or not DOCUMENT_ID.fullmatch(result["id"])):
                raise ValueError(f"Result record {line} must return only frozen document IDs")
    return rows


def check_index_controls(data, documents):
    controls = reference.index(read_result_rows(data))
    if controls.keys() != {document["id"] for document in documents}:
        raise ValueError("Index controls must cover all 940 frozen documents once")
    for doc_id, row in controls.items():
        if reference.result_ids(row["response"]) != [doc_id]:
            raise ValueError(f"Index control did not confirm the expected document: {doc_id}")
    return {"confirmed_documents": len(controls), "sha256": sha256(data).hexdigest()}


def score_no(gold, rows, no_ids):
    by_id = reference.index(rows)
    top = {rank: 0 for rank in (1, 3, 5)}
    misses = []
    for row in gold:
        if row["id"] not in no_ids:
            continue
        found = reference.result_ids(by_id[row["id"]]["response"])
        for rank in top:
            top[rank] += row["accept"][0] in found[:rank]
        if row["accept"][0] not in found:
            misses.append(row["case_id"])
    return {
        "query_count": len(no_ids),
        **{f"top{rank}_hits": hits for rank, hits in top.items()},
        "top5_miss_case_ids": misses,
    }


def latency_percentiles(values):
    ordered = sorted(values)
    return {
        "count": len(ordered),
        "p50": median(ordered),
        "p95": ordered[ceil(0.95 * len(ordered)) - 1],
    }


def latency_summary(rows, mode, term_by_id):
    if mode == "original":
        return {
            "measured_on": "browser",
            "aggregation": "one_sample_per_question",
            **latency_percentiles(row["latency_ms"] for row in rows),
        }

    by_term = {}
    for row in rows:
        term = term_by_id[row["id"]]
        by_term.setdefault(term, {}).setdefault(row["latency_ms"], None)
    return {
        "measured_on": "browser",
        "aggregation": "first_saved_sample_per_distinct_query_text",
        "query_records": len(rows),
        "distinct_query_texts": len(by_term),
        **latency_percentiles(next(iter(samples)) for samples in by_term.values()),
        "query_texts_with_multiple_latencies": sum(len(samples) > 1 for samples in by_term.values()),
        "distinct_query_latency_pairs": latency_percentiles(
            elapsed for samples in by_term.values() for elapsed in samples
        ),
    }


def fixed_five_page(app_ids, drive_ids):
    prefix = app_ids[:4]
    for doc_id in drive_ids:
        if doc_id not in prefix:
            return prefix + [doc_id]
    return app_ids[:5]


def score_fixed_five(documents, queries, gold, drive_rows, app_rows, no_ids):
    app = reference.index(app_rows)
    combined = []
    changed = set()
    for row in drive_rows:
        query_id = row["id"]
        original = reference.result_ids(app[query_id]["response"])
        page = fixed_five_page(original, reference.result_ids(row["response"]))
        if page != original:
            changed.add(query_id)
        combined.append({"id": query_id, "response": {"results": [{"id": doc_id} for doc_id in page]}})

    score = reference.score_results(documents, queries, gold, combined)
    return {
        "app_arm": "deep_context",
        "query_count": len(combined),
        "max_results": 5,
        "changed_pages": len(changed),
        "changed_withheld_pages": sum(row["id"] in changed for row in gold if not row["accept"]),
        **{key: score[key] for key in reference.COMPARISON_METRICS},
        "answer_no": score_no(gold, combined, no_ids),
        "paired_top5": reference.paired_top5(gold, app_rows, combined),
    }


def score_extra_suggestion(documents, gold, rows, app_pages, term_by_id):
    notes = {}
    for document in documents:
        fields = document["structData"]
        notes[document["id"]] = fields["title"] + "\n" + fields["text"]
    drive = reference.index(rows)
    added = withheld_added = hits = gained = lost = misses = exact_terms = 0
    for row in gold:
        query_id = row["id"]
        app_top5 = app_pages[query_id][:5]
        drive_top5 = reference.result_ids(drive[query_id]["response"])
        extra = next((doc_id for doc_id in drive_top5 if doc_id not in app_top5), None)
        added += extra is not None

        accepted = set(row["accept"])
        if not accepted:
            withheld_added += extra is not None
            continue
        app_hit = not accepted.isdisjoint(app_top5)
        combined_hit = app_hit or extra in accepted
        hits += combined_hit
        gained += combined_hit and not app_hit
        lost += app_hit and not combined_hit
        if not app_hit:
            misses += 1
            term = term_by_id[query_id]
            exact_terms += any(term in tokens(notes[doc_id]) for doc_id in accepted)
    return {
        "app_arm": "deep_context",
        "method": "append_first_new_drive_id_to_app_top5_offline",
        "suggestions_added": added,
        "withheld_suggestions_added": withheld_added,
        "top6_hits": hits,
        "gained_vs_app": gained,
        "lost_vs_app": lost,
        "app_top5_misses": misses,
        "app_top5_misses_with_exact_term_in_gold_note": exact_terms,
    }


def score(bundle, data, mode="original", index_controls=None):
    documents, queries, gold = read_frozen_bundle(bundle, reference.DOCUMENTS, reference.QUERIES, reference.GOLD)
    rows = read_result_rows(data)
    summary = reference.score_results(documents, queries, gold, rows)
    # The Agent Search scorer includes an older app baseline that this report doesn't use.
    del summary["app_baseline_top5_hits"], summary["top5_delta_vs_app_baseline"]
    term_by_id = {row["id"]: row["term"] for row in query_terms(documents, queries)} if mode == "rarest-term" else {}
    summary["latency_ms"] = latency_summary(rows, mode, term_by_id)
    if index_controls is not None:
        summary["index_controls"] = check_index_controls(index_controls, documents)
    summary["method"] = {
        "provider": "google_drive",
        "surface": "drive-web",
        "retrieval": "drive_web_search",
        "ranking": "most_relevant",
        "mode": mode,
        "input": QUERY_INPUT[mode],
        "max_results": reference.SEARCH_FIELDS["pageSize"],
        "p50": "median",
        "p95": "nearest_rank",
    }
    summary["corpus_sha256"] = reference.CORPUS_SHA256
    summary["results_sha256"] = sha256(data).hexdigest()
    summary["coverage"] = {
        "query_count": len(rows),
        "with_results": sum(bool(row["response"]["results"]) for row in rows),
    }
    summary["withheld"] = {
        "query_count": summary["without_source_queries"],
        "with_results": summary["without_source_with_results"],
        "without_results": summary["without_source_queries"] - summary["without_source_with_results"],
    }
    no_ids = selected_no_ids(gold)
    summary["answer_no"] = score_no(gold, rows, no_ids)

    pages = reference.pinned_replay(APP_REPLAY, gold, reference.APP_STUDY_FILE, reference.APP_STUDY_SHA256)
    summary["app_study"] = {}
    for arm, expected in APP_TOP5.items():
        app_rows = reference.app_result_rows(pages, arm)
        app = reference.score_results(documents, queries, gold, app_rows)
        if app["top5_hits"] != expected:
            raise ValueError(f"The pinned app replay did not reproduce {arm} Top 5 of {expected}/940")
        metrics = {key: app[key] for key in reference.COMPARISON_METRICS}
        summary["app_study"][arm] = {
            "app_used_fields": reference.APP_STUDY_FIELDS[arm],
            **metrics,
            "delta_vs_app": {key: summary[key] - value for key, value in metrics.items()},
            "paired_top5": reference.paired_top5(gold, app_rows, rows),
            "answer_no": score_no(gold, app_rows, no_ids),
        }
        if arm == "deep_context":
            summary["offline_fixed_five"] = score_fixed_five(documents, queries, gold, rows, app_rows, no_ids)

    baseline_rows = reference.pinned_baseline(HERE / "wide-replay.zip", gold)
    summary["paired_top5_vs_prior_911"] = reference.paired_top5(gold, baseline_rows, rows)
    if mode == "rarest-term":
        app_pages = {query_id: arms["deep_context"] for query_id, arms in pages.items()}
        summary["offline_extra_suggestion"] = score_extra_suggestion(documents, gold, rows, app_pages, term_by_id)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True, help="Local frozen export directory with gold")
    parser.add_argument("--results", type=Path, required=True, help="1,000 captured Drive search responses in NDJSON")
    parser.add_argument("--out", type=Path, required=True, help="Destination JSON report")
    parser.add_argument("--mode", choices=QUERY_INPUT, default="original", help="Which query text was sent to Drive")
    parser.add_argument("--index-controls", type=Path, help="Check the captured content matches for all 940 notes")
    args = parser.parse_args()
    try:
        controls = args.index_controls.read_bytes() if args.index_controls else None
        report = score(args.bundle, args.results.read_bytes(), mode=args.mode, index_controls=controls)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
