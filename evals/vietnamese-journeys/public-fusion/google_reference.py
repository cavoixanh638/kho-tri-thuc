"""Export and score the frozen 1,000-query Google Cloud Agent Search comparison."""

import argparse
from functools import lru_cache
from hashlib import sha256
import json
from math import ceil, isfinite
import os
from pathlib import Path
import re
from shutil import which
from subprocess import run
from time import perf_counter, sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zipfile import ZipFile


CORPUS_SHA256 = "55e801155d4da1c525283921560ba8d85237259a58c78ad3b98245353ec042ec"
DOCUMENTS = "documents.ndjson"
QUERIES = "queries.ndjson"
GOLD = "gold.local.ndjson"
SCHEMA = "schema.json"
MANIFEST = "manifest.json"
DOC_ID = re.compile(r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?")
EXPECTED_COUNTS = {"documents": 940, "queries": 1000, "with_source": 940, "without_source": 60}
APP_BASELINE_TOP5 = 911
# See rows_sha256 in wide-expanded-1000.json.
APP_BASELINE_FILE = "expanded-results-1000.json"
APP_BASELINE_SHA256 = "11307962ac31c059a97ee2f40257a25d92377b8bb01a2a05a29fe5f09675bc20"
APP_STUDY_FILE = "context-pages-1000.json"
APP_STUDY_SHA256 = "58996846bed1bfe39305568c6798947f658ec8c55facc201a4842340c0766571"
APP_STUDY_FIELDS = {"deep_text": ("title", "text"), "deep_context": ("title", "text", "source_path")}
COMPARISON_METRICS = ("top1_hits", "top3_hits", "top5_hits", "without_source_with_results")
CONTRACT = "agent-search-vi-title-text-v1"
API_ROOT = "https://discoveryengine.googleapis.com/v1/"
SEARCH_FIELDS = {"pageSize": 5, "languageCode": "vi"}
NAME = r"[A-Za-z0-9_-]+"
APP_CONFIG = re.compile(rf"(projects/{NAME}/locations/global/collections/default_collection)/engines/{NAME}/servingConfigs/{NAME}")
STORE = re.compile(rf"projects/{NAME}/locations/global/collections/default_collection/dataStores/{NAME}")
SEARCH_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "keyPropertyMapping": "title", "searchable": True, "retrievable": True},
        "text": {"type": "string", "keyPropertyMapping": "description", "searchable": True},
    },
}


def encode_json(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"


def encode_rows(rows):
    return b"".join(map(encode_json, rows))


def read_rows(data):
    return [json.loads(line) for line in data.split(b"\n") if line]


def index(rows):
    indexed = {row["id"]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError("Duplicate row IDs")
    return indexed


def export_bundle(corpus_file, destination):
    raw = corpus_file.read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != CORPUS_SHA256:
        raise ValueError(f"Expected frozen corpus {CORPUS_SHA256}, got {digest}")
    corpus = json.loads(raw)
    documents = [{"id": row["id"], "structData": {"title": row["title"], "text": row["note"]}}
                 for row in sorted(corpus["items"], key=lambda row: row["id"])]
    queries, gold = [], []
    for ordinal, row in enumerate(corpus["cases"], 1):
        query_id = f"q-{ordinal:04d}"
        queries.append({"id": query_id, "query": row["query"]})
        gold.append({"id": query_id, "case_id": row["id"], "accept": row["accept"]})
    check_export(documents, queries, gold)
    files = {DOCUMENTS: encode_rows(documents), QUERIES: encode_rows(queries),
             GOLD: encode_rows(gold), SCHEMA: encode_json(SEARCH_SCHEMA)}
    manifest = {
        "contract": CONTRACT,
        "source_corpus_sha256": digest,
        "counts": EXPECTED_COUNTS,
        "files": {name: {"bytes": len(data), "sha256": sha256(data).hexdigest()}
                  for name, data in files.items()},
    }
    destination.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (destination / name).write_bytes(data)
    (destination / MANIFEST).write_bytes(encode_json(manifest))
    return manifest


def check_export(documents, queries, gold):
    document_ids = index(documents).keys()
    query_ids = index(queries).keys()
    gold_ids = index(gold).keys()
    with_source = sum(bool(row["accept"]) for row in gold)
    counts = {"documents": len(documents), "queries": len(queries),
              "with_source": with_source, "without_source": len(gold) - with_source}
    if counts != EXPECTED_COUNTS or query_ids != gold_ids:
        raise ValueError(f"Unexpected benchmark counts or gold IDs: {counts}")
    if {doc_id for row in gold for doc_id in row["accept"]} != document_ids:
        raise ValueError("The gold IDs and document inventory differ")
    if len({row["case_id"] for row in gold}) != len(gold):
        raise ValueError("Duplicate original case IDs")
    for row in documents:
        if (set(row) != {"id", "structData"} or not DOC_ID.fullmatch(row["id"])
                or set(row["structData"]) != {"title", "text"}
                or not all(isinstance(value, str) for value in row["structData"].values())):
            raise ValueError("A Google document must consist of valid ID, title and text")
    if any(set(row) != {"id", "query"} or not row["query"].strip() for row in queries):
        raise ValueError("A blind query must consist of ID and question only")


def read_bundle(directory, *names):
    manifest = json.loads((directory / MANIFEST).read_bytes())
    if (manifest["source_corpus_sha256"] != CORPUS_SHA256 or manifest["contract"] != CONTRACT
            or manifest["counts"] != EXPECTED_COUNTS):
        raise ValueError("Export manifest does not describe the frozen comparison")
    decoded = []
    for name in names:
        data = (directory / name).read_bytes()
        if manifest["files"][name] != {"bytes": len(data), "sha256": sha256(data).hexdigest()}:
            raise ValueError(f"Export digest disagrees with manifest: {name}")
        decoded.append(json.loads(data) if name == SCHEMA else read_rows(data))
    return decoded


def result_ids(response):
    if "error" in response:
        raise ValueError("A provider response contains an error")
    ids = []
    for row in response.get("results", []):
        document = row.get("document", {})
        doc_id = document.get("id") or row.get("id")
        if not doc_id or (row.get("id") and row["id"] != doc_id):
            raise ValueError("Missing or inconsistent Document.id in SearchResponse")
        ids.append(doc_id)
    if len(ids) > SEARCH_FIELDS["pageSize"] or len(ids) != len(set(ids)):
        raise ValueError("SearchResponse has more than five results or duplicate document IDs")
    return ids


def score_results(documents, queries, gold, provider_rows):
    check_export(documents, queries, gold)
    docs, scored = index(documents), index(provider_rows)
    if scored.keys() != index(queries).keys():
        raise ValueError("Expected exactly one response for each of the 1,000 blind queries")
    top = {rank: 0 for rank in (1, 3, 5)}
    reciprocal_rank_total = 0.0
    false_suggestions = no_result_with_source = 0
    for row in gold:
        ids = result_ids(scored[row["id"]]["response"])
        if set(ids) - docs.keys():
            raise ValueError("SearchResponse contains a document outside the frozen inventory")
        accepted = set(row["accept"])
        if not accepted:
            false_suggestions += bool(ids)
            continue
        no_result_with_source += not ids
        position = next((i for i, doc_id in enumerate(ids, 1) if doc_id in accepted), None)
        if position is not None:
            reciprocal_rank_total += 1 / position
            for rank in top:
                top[rank] += position <= rank
    summary = {
        "query_count": len(scored),
        "eligible_queries": EXPECTED_COUNTS["with_source"],
        "top1_hits": top[1], "top3_hits": top[3], "top5_hits": top[5],
        "app_baseline_top5_hits": APP_BASELINE_TOP5,
        "top5_delta_vs_app_baseline": top[5] - APP_BASELINE_TOP5,
        "mrr_at_5": reciprocal_rank_total / EXPECTED_COUNTS["with_source"],
        "with_source_without_results": no_result_with_source,
        "without_source_queries": EXPECTED_COUNTS["without_source"],
        "without_source_with_results": false_suggestions,
    }
    latencies = [row["latency_ms"] for row in provider_rows if "latency_ms" in row]
    if latencies:
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0
               for value in latencies):
            raise ValueError("Invalid recorded search latency")
        latencies.sort()
        summary["latency_ms"] = {"count": len(latencies), "p50": latencies[ceil(0.50 * len(latencies)) - 1],
                                 "p95": latencies[ceil(0.95 * len(latencies)) - 1]}
    return summary


def pinned_replay(path, gold, filename, expected_sha256):
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive:
            data = archive.read(filename)
    else:
        data = path.read_bytes()
    if sha256(data).hexdigest() != expected_sha256:
        raise ValueError(f"{filename} must match the frozen SHA-256 ({expected_sha256})")
    replay = json.loads(data)
    if replay["corpus_sha256"] != CORPUS_SHA256:
        raise ValueError(f"{filename} uses a different corpus")
    query_by_case = {row["case_id"]: row["id"] for row in gold}
    if index(replay["rows"]).keys() != query_by_case.keys():
        raise ValueError(f"{filename} does not cover every original case")
    return {query_by_case[row["id"]]: row["pages"] for row in replay["rows"]}


def app_result_rows(pages_by_query, arm):
    return [{"id": query_id, "response": {"results": [{"id": doc_id} for doc_id in pages[arm]]}}
            for query_id, pages in pages_by_query.items()]


def pinned_baseline(path, gold):
    pages = pinned_replay(path, gold, APP_BASELINE_FILE, APP_BASELINE_SHA256)
    return app_result_rows(pages, "open")


def paired_top5(gold, app_rows, google_rows):
    app = index(app_rows)
    google = index(google_rows)
    categories = {(False, True): "recovered_app_miss", (True, False): "lost_app_hit",
                  (True, True): "both_hit", (False, False): "both_miss"}
    results = {label: [] for label in categories.values()}
    for row in gold:
        accepted = set(row["accept"])
        if accepted:
            app_hit = bool(accepted.intersection(result_ids(app[row["id"]]["response"])))
            google_hit = bool(accepted.intersection(result_ids(google[row["id"]]["response"])))
            results[categories[app_hit, google_hit]].append(row["case_id"])
    return {label: {"count": len(case_ids), **({"case_ids": case_ids} if label != "both_hit" else {})}
            for label, case_ids in results.items()}


@lru_cache(maxsize=1)
def gcloud_token():
    executable = which("gcloud")
    if not executable:
        raise ValueError("Set GOOGLE_OAUTH_ACCESS_TOKEN or sign in with the Google Cloud CLI")
    result = run([executable, "auth", "print-access-token"], capture_output=True, text=True, timeout=30)
    if result.returncode or not result.stdout.strip():
        raise ValueError("Google Cloud CLI could not provide an access token")
    return result.stdout.strip()


def google_request(resource, *, body=None, params=None, allow_missing=False):
    host = API_ROOT + resource
    if params:
        host += "?" + urlencode(params)
    manual_token = os.environ.get("GOOGLE_OAUTH_ACCESS_TOKEN", "").strip()
    headers = {"Content-Type": "application/json"}
    if quota_project := os.environ.get("GOOGLE_CLOUD_QUOTA_PROJECT"):
        headers["x-goog-user-project"] = quota_project
    payload = encode_json(body) if body is not None else None
    for attempt in range(2):
        headers["Authorization"] = f"Bearer {manual_token or gcloud_token()}"
        request = Request(host, data=payload, headers=headers)
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 401 and not manual_token and attempt == 0:
                gcloud_token.cache_clear()
                continue
            if error.code == 404 and allow_missing:
                return None
            try:
                status = json.load(error).get("error", {}).get("status", "HTTP error")
            except (json.JSONDecodeError, UnicodeDecodeError):
                status = "HTTP error"
            raise ValueError(f"Google Cloud returned HTTP {error.code} ({status})") from None


def check_store_name(store):
    if not STORE.fullmatch(store):
        raise ValueError("Supply a full data store resource name in global/default_collection")


def check_remote_schema(store):
    check_store_name(store)
    schema = google_request(f"{store}/schemas/default_schema")
    definition = schema.get("structSchema")
    if definition is None and "jsonSchema" in schema:
        definition = json.loads(schema["jsonSchema"])
    properties = (definition or {}).get("properties", {})
    for key, expected in SEARCH_SCHEMA["properties"].items():
        field = properties.get(key, {})
        if (field.get("type") != "string" or field.get("keyPropertyMapping") != expected["keyPropertyMapping"]
                or field.get("searchable", True) is not True):
            raise ValueError(f"The Google schema must index searchable field {key} with its expected mapping")


def check_remote_engine(engine, store_id):
    search = engine.get("searchEngineConfig", {})
    if (engine.get("dataStoreIds") != [store_id]
            or engine.get("solutionType") != "SOLUTION_TYPE_SEARCH"
            or search.get("searchTier", "SEARCH_TIER_STANDARD") != "SEARCH_TIER_STANDARD"
            or search.get("searchAddOns")):
        raise ValueError("The Google app must use Standard search and only the exact benchmark data store")


def branch_documents(store):
    check_store_name(store)
    params = {"pageSize": 100}
    results = []
    resource = f"{store}/branches/default_branch/documents"
    while True:
        response = google_request(resource, params=params)
        results.extend(response.get("documents", []))
        if len(results) > EXPECTED_COUNTS["documents"]:
            raise ValueError("The cloud data store contains additional documents")
        page_token = response.get("nextPageToken")
        if not page_token:
            return index(results)
        params["pageToken"] = page_token


def read_remote_inventory(store, documents):
    expected = index(documents)
    actual = branch_documents(store)
    for doc_id, row in actual.items():
        fields = row.get("structData")
        if fields is None and "jsonData" in row:
            fields = json.loads(row["jsonData"])
        if doc_id not in expected or fields != expected[doc_id]["structData"]:
            raise ValueError("The Google data store includes a different document or altered fields")
    return actual


def wait_for_index(store, documents, timeout):
    deadline = perf_counter() + timeout
    while True:
        actual = read_remote_inventory(store, documents)
        ready = 0
        failures = []
        for doc_id, row in actual.items():
            status = row.get("indexStatus", {})
            if errors := status.get("errorSamples"):
                failures.append((doc_id, [error.get("code") for error in errors]))
            elif not status.get("pendingMessage") and (row.get("indexTime") or status.get("indexTime")):
                ready += 1
        if failures:
            raise ValueError(f"Google reported index errorSamples for {len(failures)} documents "
                             f"(sample IDs and status codes: {failures[:5]})")
        if ready == len(documents):
            return
        remaining = deadline - perf_counter()
        if remaining <= 0:
            raise ValueError(f"Only {ready}/{len(documents)} documents indexed. "
                             f"The branch lists {len(actual)} documents. Retry when indexing is complete.")
        sleep(min(15, remaining))


def wait_operation(operation):
    name = operation.get("name", "")
    if not re.fullmatch(rf"projects/{NAME}/locations/global/(?:{NAME}/)*operations/{NAME}", name):
        raise ValueError("Google returned an unexpected operation resource name")
    deadline = perf_counter() + 600
    while not operation.get("done"):
        if perf_counter() >= deadline:
            raise ValueError(f"Google operation still running after 10 minutes: {name}")
        sleep(2)
        operation = google_request(name)
    if operation.get("error"):
        raise ValueError(f"Google operation failed: {name}")
    return operation


def provision(project, store_id, engine_id, schema):
    if not re.fullmatch(NAME, project) or not all(DOC_ID.fullmatch(value) for value in (store_id, engine_id)):
        raise ValueError("Supply a project and valid data store and app IDs")
    collection = f"projects/{project}/locations/global/collections/default_collection"
    store = f"{collection}/dataStores/{store_id}"
    engine = f"{collection}/engines/{engine_id}"
    entry = google_request(store, allow_missing=True)
    if entry is None:
        wait_operation(google_request(f"{collection}/dataStores", params={"dataStoreId": store_id}, body={
            "displayName": store_id, "industryVertical": "GENERIC", "solutionTypes": ["SOLUTION_TYPE_SEARCH"],
            "contentConfig": "NO_CONTENT", "startingSchema": {"structSchema": schema},
        }))
    check_remote_schema(store)
    entry = google_request(engine, allow_missing=True)
    if entry is None:
        wait_operation(google_request(f"{collection}/engines", params={"engineId": engine_id}, body={
            "displayName": engine_id, "industryVertical": "GENERIC", "solutionType": "SOLUTION_TYPE_SEARCH",
            "dataStoreIds": [store_id], "searchEngineConfig": {"searchTier": "SEARCH_TIER_STANDARD"},
        }))
        entry = google_request(engine)
    check_remote_engine(entry, store_id)
    return {"data_store": store, "serving_config": f"{engine}/servingConfigs/default_search"}


def wait_import(operation, count):
    operation = wait_operation(operation)
    metadata = operation.get("metadata", {})
    if (operation.get("response", {}).get("errorSamples")
            or int(metadata.get("failureCount", 0))
            or int(metadata.get("successCount", count)) != count):
        raise ValueError(f"Import did not finish successfully for all {count} documents: {operation['name']}")


def import_documents(store, documents):
    check_remote_schema(store)
    actual = read_remote_inventory(store, documents)
    missing = [document for document in documents if document["id"] not in actual]
    for start in range(0, len(missing), 100):
        batch = missing[start:start + 100]
        response = google_request(f"{store}/branches/0/documents:import",
                                  body={"inlineSource": {"documents": batch},
                                        "reconciliationMode": "INCREMENTAL"})
        wait_import(response, len(batch))
    listed = len(read_remote_inventory(store, documents))
    if listed != len(documents):
        raise ValueError(f"The Google data store lists {listed}/{len(documents)} documents after import")
    return {"imported": len(missing), "verified": len(documents)}


def read_checkpoint(path):
    if not path.exists():
        return {}
    with path.open("r+b") as handle:
        data = handle.read()
        if data and not data.endswith(b"\n"):
            offset = data.rfind(b"\n") + 1
            try:
                json.loads(data[offset:])
            except (json.JSONDecodeError, UnicodeDecodeError):
                handle.truncate(offset)
                data = data[:offset]
            else:
                handle.write(b"\n")
    return index(read_rows(data))


def collect_results(config, store, bundle, out, index_wait_seconds=900):
    if index_wait_seconds < 0:
        raise ValueError("The indexing wait must be non-negative")
    match = APP_CONFIG.fullmatch(config)
    if not match or not store.startswith(f"{match[1]}/dataStores/"):
        raise ValueError("Supply the app serving config and data store in the same global collection")
    check_store_name(store)
    documents, queries = read_bundle(bundle, DOCUMENTS, QUERIES)
    if len(documents) != 940 or len(queries) != 1000:
        raise ValueError("Wrong comparison input counts")
    engine = google_request(config.rsplit("/servingConfigs/", 1)[0])
    check_remote_engine(engine, store.rsplit("/", 1)[-1])
    check_remote_schema(store)
    wait_for_index(store, documents, index_wait_seconds)

    receipt = out.with_name(out.name + ".receipt.json")
    config_data = encode_json({"serving_config": config, "data_store": store, "request": SEARCH_FIELDS,
                               "bundle_sha256": sha256((bundle / MANIFEST).read_bytes()).hexdigest()})
    if receipt.exists():
        if receipt.read_bytes() != config_data:
            raise ValueError("Existing response file is for a different run configuration")
    elif out.exists():
        raise ValueError("Existing responses lack a run receipt")
    else:
        receipt.write_bytes(config_data)

    partial = read_checkpoint(out)
    if partial.keys() - index(queries).keys():
        raise ValueError("Unexpected query IDs in existing responses")
    inventory = index(documents).keys()
    for row in partial.values():
        if set(result_ids(row["response"])) - inventory:
            raise ValueError("Existing responses contain an unknown document ID")
    with out.open("ab") as handle:
        for row in queries:
            if row["id"] in partial:
                continue
            start = perf_counter()
            response = google_request(f"{config}:search", body={**SEARCH_FIELDS, "query": row["query"]})
            latency = round((perf_counter() - start) * 1000, 2)
            ids = result_ids(response)
            if set(ids) - inventory:
                raise ValueError("The provider returned an unknown document ID")
            handle.write(encode_json({"id": row["id"], "response": {"results": [{"id": doc_id} for doc_id in ids]},
                                      "latency_ms": latency}))
            handle.flush()
    return {"previously_collected": len(partial), "new_searches": len(queries) - len(partial)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    export = actions.add_parser("export", help="Write the local document, query, gold and hash files")
    export.add_argument("--corpus", type=Path, required=True)
    export.add_argument("--bundle", type=Path, required=True)
    verify = actions.add_parser("verify", help="Check local file hashes, schema and membership")
    verify.add_argument("--bundle", type=Path, required=True)
    grade = actions.add_parser("score", help="Score saved provider top-five IDs locally using gold")
    grade.add_argument("--bundle", type=Path, required=True)
    grade.add_argument("--results", type=Path, required=True)
    grade.add_argument("--baseline", type=Path, help="Pinned expanded-results-1000.json or its wide-replay.zip")
    grade.add_argument("--app-study", type=Path, help="Pinned context-pages-1000.json or its context-replay.zip")
    setup = actions.add_parser("provision", help="Create or verify the dedicated Standard Google resources")
    setup.add_argument("--bundle", type=Path, required=True)
    setup.add_argument("--project", required=True)
    setup.add_argument("--store-id", required=True)
    setup.add_argument("--engine-id", required=True)
    upload = actions.add_parser("import", help="Import verified missing notes into an existing Google data store")
    upload.add_argument("--bundle", type=Path, required=True)
    upload.add_argument("--store", required=True)
    search = actions.add_parser("search", help="Verify the cloud inventory and submit the blind queries")
    search.add_argument("--bundle", type=Path, required=True)
    search.add_argument("--store", required=True)
    search.add_argument("--serving-config", required=True)
    search.add_argument("--out", type=Path, required=True)
    search.add_argument("--index-wait-seconds", type=int, default=900)
    args = parser.parse_args()
    if args.action == "export":
        summary = export_bundle(args.corpus, args.bundle)
    elif args.action == "verify":
        documents, queries, gold, schema = read_bundle(args.bundle, DOCUMENTS, QUERIES, GOLD, SCHEMA)
        if schema != SEARCH_SCHEMA:
            raise ValueError("Export schema differs from the comparison schema")
        check_export(documents, queries, gold)
        summary = EXPECTED_COUNTS
    elif args.action == "score":
        documents, queries, gold = read_bundle(args.bundle, DOCUMENTS, QUERIES, GOLD)
        google_rows = read_rows(args.results.read_bytes())
        summary = score_results(documents, queries, gold, google_rows)
        if args.baseline:
            app_rows = pinned_baseline(args.baseline, gold)
            baseline = score_results(documents, queries, gold, app_rows)
            if baseline["top5_hits"] != APP_BASELINE_TOP5:
                raise ValueError("The supplied app baseline does not reproduce 911/940 in the top five")
            summary["app_baseline"] = {key: baseline[key] for key in COMPARISON_METRICS}
            summary["delta_vs_app_baseline"] = {key: summary[key] - baseline[key] for key in COMPARISON_METRICS}
            summary["paired_top5"] = paired_top5(gold, app_rows, google_rows)
        if args.app_study:
            pages = pinned_replay(args.app_study, gold, APP_STUDY_FILE, APP_STUDY_SHA256)
            summary["app_study"] = {}
            for arm, fields in APP_STUDY_FIELDS.items():
                app_rows = app_result_rows(pages, arm)
                app = score_results(documents, queries, gold, app_rows)
                metrics = {key: app[key] for key in COMPARISON_METRICS}
                summary["app_study"][arm] = {
                    "app_used_fields": fields,
                    **metrics,
                    "delta_vs_app": {key: summary[key] - value for key, value in metrics.items()},
                    "paired_top5": paired_top5(gold, app_rows, google_rows),
                }
    elif args.action == "provision":
        schema, = read_bundle(args.bundle, SCHEMA)
        if schema != SEARCH_SCHEMA:
            raise ValueError("Export schema differs from the comparison schema")
        summary = provision(args.project, args.store_id, args.engine_id, schema)
    elif args.action == "import":
        documents, = read_bundle(args.bundle, DOCUMENTS)
        summary = import_documents(args.store, documents)
    else:
        summary = collect_results(args.serving_config, args.store, args.bundle, args.out, args.index_wait_seconds)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
